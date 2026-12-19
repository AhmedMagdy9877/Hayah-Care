from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.care_services.models import CareService, ServicePrice


def create(db: Session, data: dict):
    service = CareService(**data)

    db.add(service)
    db.flush()

    return service


def create_price(db: Session, service_id: int, data: dict):
    price = ServicePrice(service_id=service_id, **data)

    db.add(price)
    db.flush()

    return price


def get_by_id(db: Session, service_id: int):
    statement = (
        select(CareService)
        .options(selectinload(CareService.price))
        .where(CareService.id == service_id)
        .execution_options(populate_existing=True)
    )

    return db.scalars(statement).first()


def get_by_slug(db: Session, slug: str):
    statement = select(CareService).where(CareService.slug == slug)

    return db.scalars(statement).first()


def get_all(db: Session, only_active: bool):
    # selectinload => 2 queries total instead of 1 + N (the N+1 problem)
    statement = select(CareService).options(selectinload(CareService.price))

    if only_active:
        statement = statement.where(CareService.is_active.is_(True))

    statement = statement.order_by(CareService.sort_order, CareService.id)

    return db.scalars(statement).all()


def update(db: Session, service: CareService, data: dict):
    for key, value in data.items():
        setattr(service, key, value)

    db.flush()
    return service


def update_price(db: Session, price: ServicePrice, data: dict):
    for key, value in data.items():
        setattr(price, key, value)

    db.flush()
    return price
