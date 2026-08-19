"""Seed sản phẩm mẫu cho fanpage gà. Idempotent: upsert theo tên sản phẩm.

Chạy: python scripts/seed_products.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import Product

PRODUCTS = [
    {
        "name": "Gà Ai Cập Vằn",
        "description": "Gà giống Ai Cập vằn 1 ngày tuổi, khỏe mạnh, tỷ lệ nuôi sống cao.",
        "category": "ga-ai-cap",
        "unit": "con",
        "price": 20000,
    },
    {
        "name": "Gà Ri",
        "description": "Gà Ri thuần chủng, thịt thơm ngon, phù hợp nuôi thả vườn.",
        "category": "ga-ri",
        "unit": "con",
        "price": 25000,
    },
    {
        "name": "Gà Đông Tảo",
        "description": "Gà Đông Tảo giống, chân to, đẹp.",
        "category": "ga-dong-tao",
        "unit": "con",
        "price": 80000,
    },
    {
        "name": "Combo Nuôi Gà Sân Thượng",
        "description": "Combo trọn gói nuôi gà sân thượng: gà giống + thức ăn + hướng dẫn chăm sóc.",
        "category": "combo",
        "unit": "combo",
        "price": 350000,
    },
    {
        "name": "Thức Ăn Gà Công Nghiệp",
        "description": "Cám gà công nghiệp các giai đoạn: úm, dò, đẻ.",
        "category": "thuc-an",
        "unit": "bao",
        "price": 180000,
    },
]


def run() -> None:
    with SessionLocal() as db:
        for p in PRODUCTS:
            existing = db.execute(
                select(Product).where(Product.name == p["name"])
            ).scalar_one_or_none()
            if existing:
                for k, v in p.items():
                    setattr(existing, k, v)
            else:
                db.add(Product(**p))
        db.commit()
        count = db.execute(select(Product)).scalars().all()
        print(f"Seed products OK: {len(count)} products")


if __name__ == "__main__":
    run()