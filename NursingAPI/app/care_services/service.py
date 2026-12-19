from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.care_services import repository
from app.care_services.schemas import ServiceResponse
from app.core import cache
from app.catalog import service as catalog
from app.catalog.models import ServiceCategory
from app.core.domain_errors import DomainError
from app.core.exceptions import (
    ServiceAlreadyExistsError,
    ServiceNotFoundError,
)

PUBLIC_CACHE_KEY = "cache:services:public"


def _check_category(db: Session, category_id):
    if category_id is not None and db.get(ServiceCategory, category_id) is None:
        raise DomainError(422, "CATEGORY_NOT_FOUND", "التصنيف غير موجود.", fields={"category_id": "اختر تصنيفًا موجودًا."})


def _drop_nones(data: dict) -> dict:
    return {k: v for k, v in data.items() if v is not None}


# ---------------- public ----------------

def get_public_services(db: Session) -> list[dict]:
    cached = cache.get_json(PUBLIC_CACHE_KEY)

    if cached is not None:
        return cached

    services = repository.get_all(db, only_active=True)

    data = [
        ServiceResponse.model_validate(s).model_dump(mode="json")
        for s in services
    ]

    cache.set_json(PUBLIC_CACHE_KEY, data)

    return data


def get_public_service_by_slug(db: Session, slug: str) -> dict:
    for item in get_public_services(db):
        if item["slug"] == slug:
            return item

    raise ServiceNotFoundError(f"Service '{slug}' does not exist")


# ---------------- admin ----------------

def get_all_services(db: Session):
    return repository.get_all(db, only_active=False)


def get_service(db: Session, service_id: int):
    service = repository.get_by_id(db, service_id)

    if service is None:
        raise ServiceNotFoundError(f"Service {service_id} does not exist")

    return service


def create_service(db: Session, data: dict):
    _check_category(db, data.get("category_id"))
    price_data = _drop_nones(data.pop("price", None) or {})

    try:
        if repository.get_by_slug(db, data["slug"]):
            raise ServiceAlreadyExistsError(
                "A service with this slug already exists"
            )

        service = repository.create(db, data)

        # 1:1 invariant: every service ALWAYS has a price row
        # (amount NULL until the owner decides)
        repository.create_price(db, service.id, price_data)

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        raise ServiceAlreadyExistsError(
            "Service already exists or violates a database constraint"
        ) from exc

    except Exception:
        db.rollback()
        raise

    catalog.invalidate()

    return repository.get_by_id(db, service.id)


def update_service(db: Session, service_id: int, data: dict):
    service = get_service(db, service_id)

    data = {k: v for k, v in data.items() if v is not None or k in ("category_id", "default_duration_minutes")}
    _check_category(db, data.get("category_id"))

    if not data:
        return service

    try:
        if "slug" in data:
            existing = repository.get_by_slug(db, data["slug"])

            if existing and existing.id != service_id:
                raise ServiceAlreadyExistsError(
                    "A service with this slug already exists"
                )

        repository.update(db, service, data)

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        raise ServiceAlreadyExistsError(
            "Service already exists or violates a database constraint"
        ) from exc

    except Exception:
        db.rollback()
        raise

    catalog.invalidate()

    return repository.get_by_id(db, service_id)


def update_service_price(db: Session, service_id: int, data: dict):
    service = get_service(db, service_id)

    # amount / includes_* may legitimately be None (= "not decided yet"),
    # but unit is NOT NULL in the DB
    if data.get("unit") is None:
        data.pop("unit", None)

    try:
        if service.price is None:
            repository.create_price(db, service.id, data)
        else:
            repository.update_price(db, service.price, data)

        db.commit()

    except Exception:
        db.rollback()
        raise

    catalog.invalidate()

    return repository.get_by_id(db, service_id)
