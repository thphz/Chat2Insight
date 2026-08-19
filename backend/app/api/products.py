"""API Products — danh sách sản phẩm gà giống / combo."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Message, MessageAnalysis, Product
from app.schemas.schemas import ProductOut

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("", response_model=list[ProductOut])
def list_products(
    include_inactive: bool = Query(False),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    stmt = select(Product)
    if not include_inactive:
        stmt = stmt.where(Product.is_active.is_(True))
    return db.execute(stmt.order_by(Product.category, Product.name)).scalars().all()


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    p = db.get(Product, product_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy sản phẩm")
    return p