"""API Insights — "vì sao khách không mua": funnel, drop-off, objection breakdown."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.services import analytics_service

router = APIRouter(prefix="/api/insights", tags=["insights"])


@router.get("/summary")
def insights_summary(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return analytics_service.insights_summary(db)


@router.get("/funnel")
def funnel(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return {"stages": analytics_service.funnel_distribution(db)}


@router.get("/dropoff")
def dropoff(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return {"steps": analytics_service.dropoff(db)}


@router.get("/objections")
def objections(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return {"objections": analytics_service.objection_distribution(db)}


@router.get("/lost-customers")
def lost_customers(
    limit: int = Query(10, ge=1, le=50),
    min_count: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    return {
        "reasons": analytics_service.lost_customer_reasons(db, limit=limit, min_count=min_count)
    }