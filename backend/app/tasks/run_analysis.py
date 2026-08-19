"""Celery task chạy AI analysis cho hội thoại chưa phân tích."""

import logging

from app.core.database import SessionLocal
from app.pipelines.analysis import analyze_all
from app.worker import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="run_analysis")
def run_analysis(limit: int | None = None, force: bool = False, workers: int = 6) -> dict:
    with SessionLocal() as db:
        stats = analyze_all(db, limit=limit, force=force, workers=workers)
    logger.info("Celery run_analysis: %s", stats)
    return stats