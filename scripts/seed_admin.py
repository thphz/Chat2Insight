"""Tạo admin user từ .env (ADMIN_USERNAME / ADMIN_PASSWORD). Idempotent.

Chạy: cd backend && python ../scripts/seed_admin.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User


def run() -> int:
    settings = get_settings()
    if not settings.ADMIN_PASSWORD or settings.ADMIN_PASSWORD == "change-me":
        print("ADMIN_PASSWORD chưa set trong .env")
        return 1
    with SessionLocal() as db:
        existing = db.execute(
            select(User).where(User.username == settings.ADMIN_USERNAME)
        ).scalar_one_or_none()
        if existing:
            existing.hashed_password = hash_password(settings.ADMIN_PASSWORD)
            print(f"Updated admin '{existing.username}'")
        else:
            db.add(
                User(
                    username=settings.ADMIN_USERNAME,
                    hashed_password=hash_password(settings.ADMIN_PASSWORD),
                )
            )
            print(f"Created admin '{settings.ADMIN_USERNAME}'")
        db.commit()
    return 0


if __name__ == "__main__":
    sys.exit(run())