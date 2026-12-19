from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.customers.models import Customer


def get_by_phone(db: Session, phone: str):
    statement = select(Customer).where(Customer.phone == phone)

    return db.scalars(statement).first()


def get_or_create(db: Session, phone: str, full_name: str):
    """
    Race-safe "get or create" by phone.

    check-then-insert is NOT safe: two simultaneous requests from a new
    phone would both see "not found" and the 2nd INSERT would crash on the
    UNIQUE(phone). ON CONFLICT DO NOTHING lets the database arbitrate.

    We keep the FIRST name: the public form is unauthenticated, so we don't
    let a later submission overwrite someone else's stored name.
    (Each request still stores its own requester_name.)
    """
    statement = (
        pg_insert(Customer)
        .values(phone=phone, full_name=full_name)
        .on_conflict_do_nothing(index_elements=["phone"])
    )

    db.execute(statement)

    return db.scalars(
        select(Customer).where(Customer.phone == phone)
    ).one()
