"""OpenRouter LLM client abstraction (JSON mode) với Redis cache + fallback.

Nguyên tắc (plan.md §8): Rule-based trước, LLM sau. Module này chỉ là tầng vận chuyển
LLM — các module ai/intent, ai/entity,... quyết định khi nào gọi LLM và fallback rule.

Không có API key / LLM lỗi → raise LLMUnavailableError để caller dùng rule-based.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_SYSTEM = (
    "Bạn là một trợ lý phân tích hội thoại bán hàng tiếng Việt. "
    "Luôn trả về JSON hợp lệ, không thêm văn bản ngoài JSON."
)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


class LLMError(Exception):
    pass


class LLMUnavailableError(LLMError):
    """Không có key hoặc API lỗi liên tục — caller nên dùng rule-based."""


class LLMClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    # --- cache ---
    def _cache_key(self, system: str, user: str, model: str) -> str:
        raw = f"{model}|{system}|{user}".encode("utf-8")
        return "llm:" + hashlib.sha256(raw).hexdigest()

    def _cache_get(self, key: str) -> Any | None:
        try:
            import redis

            r = redis.Redis.from_url(self.settings.REDIS_URL)
            val = r.get(key)
            return json.loads(val) if val else None
        except Exception:  # noqa: BLE001 — cache không bắt buộc
            return None

    def _cache_set(self, key: str, value: Any) -> None:
        try:
            import redis

            r = redis.Redis.from_url(self.settings.REDIS_URL)
            r.set(key, json.dumps(value, ensure_ascii=False), ex=self.settings.LLM_CACHE_TTL)
        except Exception:  # noqa: BLE001
            pass

    # --- core call ---
    def chat_json(
        self,
        user_payload: str,
        system_prompt: str = DEFAULT_SYSTEM,
        max_tokens: int | None = None,
    ) -> dict:
        """Gọi LLM, yêu cầu JSON, trả dict đã parse. Cache theo prompt hash."""
        if not self.settings.OPENROUTER_API_KEY:
            raise LLMUnavailableError("OPENROUTER_API_KEY chưa set trong .env")

        model = self.settings.LLM_MODEL
        key = self._cache_key(system_prompt, user_payload, model)
        cached = self._cache_get(key)
        if cached is not None:
            return cached

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_payload},
            ],
            "temperature": self.settings.LLM_TEMPERATURE,
            "max_tokens": max_tokens or self.settings.LLM_MAX_TOKENS,
        }
        headers = {
            "Authorization": f"Bearer {self.settings.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        }
        url = f"{self.settings.OPENROUTER_BASE_URL}/chat/completions"

        last_err: Exception | None = None
        for attempt in range(3):
            try:
                with httpx.Client(timeout=120) as client:
                    resp = client.post(url, json=payload, headers=headers)
                if resp.status_code == 401:
                    raise LLMUnavailableError("OpenRouter 401 — API key không hợp lệ")
                if resp.status_code != 200:
                    raise LLMError(f"OpenRouter {resp.status_code}: {resp.text[:300]}")
                data = resp.json()
                message = data["choices"][0]["message"]
                content = message.get("content")
                if content is None:
                    # Model reasoning (vd poolside/laguna free) dùng hết token cho
                    # reasoning nên content rỗng — coi như lỗi để retry/fallback rule.
                    reasoning = message.get("reasoning") or ""
                    raise LLMError(f"LLM trả content rỗng (reasoning chiếm token). {reasoning[:120]}")
                parsed = self._parse_json(content)
                if parsed is not None:
                    self._cache_set(key, parsed)
                    return parsed
                raise LLMError(f"Không parse được JSON từ LLM: {content[:200]}")
            except LLMUnavailableError:
                raise
            except (LLMError, KeyError, IndexError) as exc:
                last_err = exc
                wait = 2**attempt
                logger.warning("LLM lỗi (attempt %d) — chờ %ds: %s", attempt + 1, wait, exc)
                time.sleep(wait)
        raise LLMUnavailableError(f"LLM thất bại sau retry: {last_err}")

    def _parse_json(self, content: str | None) -> dict | None:
        """Parse JSON từ response LLM — xử lý trường hợp bọc ```json``` hoặc văn bản thừa."""
        if not content:
            return None
        m = _JSON_BLOCK_RE.search(content)
        if m:
            content = m.group(1)
        try:
            obj = json.loads(content)
            return obj if isinstance(obj, dict) else None
        except json.JSONDecodeError:
            # cắt từ dấu { đầu tới } cuối
            start = content.find("{")
            end = content.rfind("}")
            if start != -1 and end != -1 and end > start:
                try:
                    obj = json.loads(content[start : end + 1])
                    return obj if isinstance(obj, dict) else None
                except json.JSONDecodeError:
                    return None
            return None