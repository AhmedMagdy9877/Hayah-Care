from sqlalchemy import select
from sqlalchemy.orm import Session

from app.areas.models import Area


def create(db: Session, data: dict):
    area = Area(**data)

    db.add(area)
    db.flush()

    return area


def get_by_id(db: Session, area_id: int):
    return db.get(Area, area_id)


def get_by_name(db: Session, name_ar: str):
    statement = select(Area).where(Area.name_ar == name_ar)

    return db.scalars(statement).first()


def get_all(db: Session, only_active: bool):
    statement = select(Area)

    if only_active:
        statement = statement.where(Area.is_active.is_(True))

    return db.scalars(statement.order_by(Area.name_ar)).all()


def update(db: Session, area: Area, data: dict):
    for key, value in data.items():
        setattr(area, key, value)

    db.flush()
    return area
