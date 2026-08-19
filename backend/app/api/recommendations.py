"""API endpoint cho recommendations (follow-up + cải thiện bán hàng)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.services import recommendation_service

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


@router.get("")
def list_recommendations(
    db: Session = Depends(get_db),
    limit: int = Query(10, ge=1, le=50),
    use_llm: bool = Query(False),
    _user=Depends(get_current_user),
):
    """Top đề xuất: cải thiện bán hàng + hội thoại cần follow-up."""
    return recommendation_service.build_recommendations(db, limit=limit, use_llm=use_llm)