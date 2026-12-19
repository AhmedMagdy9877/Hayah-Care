from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import AdminUser


def create(db: Session, data: dict):
    admin = AdminUser(**data)

    db.add(admin)
    db.flush()

    return admin


def get_by_id(db: Session, admin_id: int):
    return db.get(AdminUser, admin_id)


def get_by_email(db: Session, email: str):
    # matches the unique index on lower(email)
    statement = select(AdminUser).where(
        func.lower(AdminUser.email) == email.lower()
    )

    return db.scalars(statement).first()


def list_users(db: Session):
    statement = select(AdminUser).order_by(func.lower(AdminUser.full_name), AdminUser.id)

    return db.scalars(statement).all()


def touch_last_login(db: Session, admin: AdminUser):
    admin.last_login_at = datetime.now(timezone.utc)

    db.flush()
