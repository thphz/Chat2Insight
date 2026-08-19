"""CLI đồng bộ toàn bộ hội thoại Facebook Messenger vào PostgreSQL.

Chạy:
    cd backend && python ../scripts/sync_facebook.py

Cần `.env` với PAGE_ID, PAGE_NAME, PAGE_TOKEN (backend/app/core/config.py đọc .env
từ thư mục làm việc — chạy từ `backend/`).
"""

import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.pipelines.ingestion import sync_all_conversations  # noqa: E402
from app.services.facebook_service import FacebookService  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("sync_facebook")


def main() -> int:
    settings = get_settings()
    if not settings.PAGE_TOKEN:
        logger.error("Thiếu PAGE_TOKEN trong .env")
        return 1
    if not settings.PAGE_ID:
        logger.error("Thiếu PAGE_ID trong .env")
        return 1

    svc = FacebookService(
        page_id=settings.PAGE_ID,
        token=settings.PAGE_TOKEN,
        page_name=settings.PAGE_NAME,
        version=settings.GRAPH_API_VERSION,
    )

    skip_existing = "--skip-existing" in sys.argv
    max_messages = None
    hours_back = settings.SYNC_HOURS_BACK
    for i, arg in enumerate(sys.argv):
        if arg == "--max-messages" and i + 1 < len(sys.argv):
            max_messages = int(sys.argv[i + 1])
        if arg == "--hours-back" and i + 1 < len(sys.argv):
            hours_back = int(sys.argv[i + 1])

    min_updated_time = None
    if not skip_existing:
        min_updated_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        logger.info("Cửa sổ sync: từ %s trở lại", min_updated_time.isoformat())

    with SessionLocal() as db:
        stats = sync_all_conversations(
            db, svc,
            skip_existing=skip_existing,
            max_messages=max_messages,
            min_updated_time=min_updated_time,
        )
    logger.info("Sync xong: %s", stats)
    return 0 if stats["errors"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())