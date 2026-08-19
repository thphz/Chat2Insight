"""Celery task đồng bộ hội thoại Facebook Messenger (sync định kỳ)."""

import logging

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.pipelines.ingestion import sync_all_conversations
from app.services.facebook_service import FacebookService
from app.worker import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="sync_facebook")
def sync_facebook() -> dict:
    settings = get_settings()
    svc = FacebookService(
        page_id=settings.PAGE_ID,
        token=settings.PAGE_TOKEN,
        page_name=settings.PAGE_NAME,
        version=settings.GRAPH_API_VERSION,
    )
    with SessionLocal() as db:
        stats = sync_all_conversations(db, svc)
    logger.info("Celery sync_facebook: %s", stats)
    return stats