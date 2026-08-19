from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Customer
from app.schemas.schemas import CustomerOut

router = APIRouter(prefix="/api/customers", tags=["customers"])


@router.get("", response_model=list[CustomerOut])
def list_customers(
    q: str | None = Query(None, description="Tìm theo tên"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    stmt = select(Customer).order_by(Customer.last_seen_at.desc()).limit(limit).offset(offset)
    if q:
        stmt = stmt.where(Customer.name.ilike(f"%{q}%"))
    return db.execute(stmt).scalars().all()


@router.get("/count", response_model=int)
def count_customers(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return db.execute(select(func.count()).select_from(Customer)).scalar()


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    cust = db.get(Customer, customer_id)
    if cust is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng")
    return cust