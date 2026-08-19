"""Facebook Graph API client cho Messenger conversations/messages.

Chỉ dùng cho đọc (polling). Realtime webhook để phase sau.
Token hết hạn → raise FacebookAuthError (import phải báo lỗi rõ).
"""

from __future__ import annotations

import logging
import time
from typing import Iterator

import httpx

logger = logging.getLogger(__name__)

# Giảm ồn từ httpx (nó log từng HTTP request ở INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

MESSAGE_FIELDS = "message,from,created_time,attachments"
CONVERSATION_FIELDS = "id,updated_time,link"
DEFAULT_TIMEOUT = 60.0


class FacebookError(Exception):
    pass


class FacebookAuthError(FacebookError):
    pass


class FacebookAPIError(FacebookError):
    def __init__(self, message: str, transient: bool = False) -> None:
        super().__init__(message)
        self.transient = transient


class FacebookService:
    """Client stateless cho Graph API — mỗi method nhận token làm tham số."""

    def __init__(
        self,
        page_id: str,
        token: str,
        page_name: str = "",
        version: str = "v21.0",
        base_url: str = "https://graph.facebook.com",
    ) -> None:
        self.page_id = page_id
        self.token = token
        self.page_name = page_name
        self.version = version
        self.base_url = base_url

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{self.version}/{path}"

    def _get(self, url: str, **params) -> dict:
        """GET với pagination URL hoặc tham số; kiểm tra lỗi auth/API.

        Retry tối đa 3 lần với backoff cho lỗi transient (5xx / is_transient).
        """
        params = {k: v for k, v in params.items() if v is not None}
        if "access_token" not in params:
            params["access_token"] = self.token
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                with httpx.Client(timeout=DEFAULT_TIMEOUT) as client:
                    resp = client.get(url, params=params)
                if resp.status_code == 401:
                    raise FacebookAuthError(
                        f"Facebook token hết hạn hoặc không hợp lệ (status 401). "
                        f"Hãy cập nhật PAGE_TOKEN trong .env"
                    )
                if resp.status_code != 200:
                    # lỗi transient → retry
                    if resp.status_code >= 500:
                        raise FacebookAPIError(
                            f"Graph API error {resp.status_code}: {resp.text[:200]}",
                            transient=True,
                        )
                    raise FacebookAPIError(
                        f"Graph API error {resp.status_code}: {resp.text[:300]}"
                    )
                data = resp.json()
                if isinstance(data, dict) and "error" in data:
                    err = data["error"]
                    if err.get("code") in (190, 200, 102):
                        raise FacebookAuthError(f"Facebook auth error: {err.get('message')}")
                    if err.get("is_transient") or err.get("code") == 2:
                        raise FacebookAPIError(
                            f"Graph API transient error: {err.get('message')}", transient=True
                        )
                    raise FacebookAPIError(f"Graph API error: {err.get('message')}")
                return data
            except FacebookAPIError as exc:
                last_err = exc
                if not getattr(exc, "transient", False):
                    raise
                wait = 2**attempt
                logger.warning("Graph API transient lỗi (attempt %d) — chờ %ds: %s", attempt + 1, wait, exc)
                time.sleep(wait)
        raise FacebookAPIError(f"Graph API thất bại sau retry: {last_err}")

    def get_conversations(self, limit: int = 500) -> Iterator[dict]:
        """Iterator các hội thoại (id, updated_time, link) kèm pagination."""
        url = self._url(f"{self.page_id}/conversations")
        params = {"fields": CONVERSATION_FIELDS, "limit": limit}
        while url:
            data = self._get(url, **params)
            for conv in data.get("data", []):
                yield conv
            url = data.get("paging", {}).get("next")
            params = {}  # next URL đã chứa sẵn access_token + tham số

    def get_messages(
        self,
        conversation_id: str,
        limit: int = 500,
        max_pages: int = 2000,
        max_messages: int | None = None,
    ) -> Iterator[dict]:
        """Iterator các tin nhắn của 1 hội thoại (mới nhất trước).

        Graph API messages endpoint có thể trả page lặp/thiếu khi bị rate-limit,
        nên ta chặn vòng lặp vô hạn bằng: giới hạn pages, theo dõi cursor `after`,
        dừng khi 1 page không sinh ra tin mới nào, và giới hạn `max_messages`.
        """
        url = self._url(f"{conversation_id}/messages")
        params = {"fields": MESSAGE_FIELDS, "limit": limit}
        pages = 0
        yielded = 0
        seen_ids: set[str] = set()
        seen_after_cursors: set[str] = set()
        while url:
            pages += 1
            if pages > max_pages:
                raise FacebookError(
                    f"Conversation {conversation_id}: vượt quá {max_pages} pages — "
                    f"pagination bị lặp, bỏ qua hội thoại này"
                )
            data = self._get(url, **params)
            new_ids: list[str] = []
            for msg in data.get("data", []):
                mid = msg.get("id")
                if mid and mid not in seen_ids:
                    seen_ids.add(mid)
                    new_ids.append(mid)
                    yield msg
                    yielded += 1
                    if max_messages and yielded >= max_messages:
                        logger.warning(
                            "Conversation %s: đạt max_messages=%d — dừng sớm",
                            conversation_id, max_messages,
                        )
                        return
            # Chặn lặp cursor
            after = data.get("paging", {}).get("cursors", {}).get("after")
            if after:
                if after in seen_after_cursors:
                    logger.warning(
                        "Conversation %s: cursor lặp (%s) — dừng pagination", conversation_id, after
                    )
                    break
                seen_after_cursors.add(after)
            url = data.get("paging", {}).get("next")
            params = {}
            # Dừng an toàn: page không có tin mới (hết data hoặc pagination lỗi)
            if url and not new_ids:
                logger.warning(
                    "Conversation %s: page %d không có tin mới — dừng pagination",
                    conversation_id, pages,
                )
                break