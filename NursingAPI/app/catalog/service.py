from decimal import Decimal
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.areas.models import Area
from app.care_services.models import CareService, PriceUnit
from app.catalog.models import ServiceAreaPrice, ServiceCategory
from app.core import cache
from app.core.domain_errors import DomainError

CATEGORY_CACHE = "cache:categories:public"
VERSION_KEY = "cache:catalog:version"


def invalidate():
    cache.delete("cache:services:public", CATEGORY_CACHE)
    cache.set_json(VERSION_KEY, uuid4().hex, ttl=86400)


def public_categories(db: Session):
    cached = cache.get_json(CATEGORY_CACHE)
    if cached is not None:
        return cached
    categories = db.scalars(select(ServiceCategory).where(
        ServiceCategory.is_active.is_(True)
    ).order_by(ServiceCategory.sort_order, ServiceCategory.id)).all()
    services = db.execute(select(CareService.id, CareService.slug, CareService.category_id).where(
        CareService.is_active.is_(True), CareService.category_id.is_not(None)
    ).order_by(CareService.sort_order, CareService.id)).all()
    groups = {}
    for item in services:
        groups.setdefault(item.category_id, []).append({"id": item.id, "slug": item.slug})
    data = [{
        "id": c.id, "slug": c.slug, "title_ar": c.title_ar,
        "description_ar": c.description_ar, "icon": c.icon, "sort_order": c.sort_order,
        "services": groups.get(c.id, []),
    } for c in categories]
    cache.set_json(CATEGORY_CACHE, data)
    return data


def categories(db: Session):
    return db.scalars(select(ServiceCategory).order_by(
        ServiceCategory.sort_order, ServiceCategory.id
    )).all()


def create_category(db: Session, data: dict):
    try:
        item = ServiceCategory(**data)
        db.add(item)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(409, "CATEGORY_EXISTS", "معرّف التصنيف مستخدم بالفعل.") from exc
    invalidate()
    return item


def update_category(db: Session, category_id: int, data: dict):
    item = db.get(ServiceCategory, category_id)
    if item is None:
        raise DomainError(404, "CATEGORY_NOT_FOUND", "التصنيف غير موجود.")
    for key, value in data.items():
        if value is not None or key in ("description_ar", "icon"):
            setattr(item, key, value)
    db.commit()
    invalidate()
    return item


def area_prices(db: Session, service_id: int):
    if db.get(CareService, service_id) is None:
        raise DomainError(404, "SERVICE_NOT_FOUND", "الخدمة غير موجودة.")
    return db.scalars(select(ServiceAreaPrice).where(
        ServiceAreaPrice.service_id == service_id
    ).order_by(ServiceAreaPrice.area_id)).all()


def replace_area_prices(db: Session, service_id: int, items):
    area_prices(db, service_id)
    ids = [item.area_id for item in items]
    found = set(db.scalars(select(Area.id).where(Area.id.in_(ids))).all()) if ids else set()
    if found != set(ids):
        raise DomainError(422, "AREA_NOT_FOUND", "إحدى المناطق غير موجودة.",
                          fields={"items": "راجع المناطق المختارة."})
    db.execute(delete(ServiceAreaPrice).where(ServiceAreaPrice.service_id == service_id))
    for item in items:
        if item.amount is not None:
            db.add(ServiceAreaPrice(service_id=service_id, area_id=item.area_id, amount=item.amount))
    db.commit()
    invalidate()
    return area_prices(db, service_id)


def quote(db: Session, service_id: int, area_id: int):
    if area_id > 32767 or service_id > 2147483647:
        raise DomainError(404, "QUOTE_NOT_FOUND", "الخدمة أو المنطقة غير متاحة.")
    version = cache.get_json(VERSION_KEY) or "0"
    key = f"cache:quote:{version}:{service_id}:{area_id}"
    cached = cache.get_json(key)
    if cached is not None:
        return cached
    service = db.get(CareService, service_id)
    area = db.get(Area, area_id)
    if service is None or not service.is_active or area is None or not area.is_active:
        raise DomainError(404, "QUOTE_NOT_FOUND", "الخدمة أو المنطقة غير متاحة.")
    override = db.get(ServiceAreaPrice, (service_id, area_id))
    price = service.price
    base = override.amount if override is not None else (price.amount if price else None)
    included = price.includes_transport if price else None
    transport = Decimal("0.00") if included is True else area.transport_fee
    total = base + (transport or Decimal("0.00")) if base is not None else None
    data = {
        "service_id": service_id, "area_id": area_id,
        "price_status": "fixed" if base is not None else "on_request",
        "base_amount": base, "transport_fee": transport, "transport_included": included,
        "total": total, "currency": price.currency if price else "EGP",
        "unit": price.unit if price else PriceUnit.visit,
        "includes_supplies": price.includes_supplies if price else None,
        "note_ar": "رسوم الانتقال تُحدد حسب المنطقة" if included is not True and transport is None else None,
    }
    from app.catalog.schemas import QuoteResponse
    result = QuoteResponse.model_validate(data).model_dump(mode="json")
    cache.set_json(key, result, ttl=60)
    return result
