from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.areas.models import Area
from app.care_services.models import CareService, ServicePrice
from app.catalog import service as catalog
from app.catalog.models import ServiceAreaPrice, ServiceCategory
from scripts.seed_catalog_v2 import seed_catalog
from tests.conftest import request_payload


@pytest.mark.parametrize(
    "base,override,included,fee,status,total,transport,note",
    [
        ("100", "140", True, "20", "fixed", "140.00", "0.00", False),
        ("100", None, False, "20", "fixed", "120.00", "20.00", False),
        ("100", None, None, None, "fixed", "100.00", None, True),
        (None, None, False, "20", "on_request", None, "20.00", False),
        (None, "75", None, "5", "fixed", "80.00", "5.00", False),
        (None, None, True, None, "on_request", None, "0.00", False),
    ],
)
def test_quote_rules(client, db, seeded, base, override, included, fee, status, total, transport, note):
    service = db.scalar(select(CareService).where(CareService.slug == "injections-iv"))
    area = db.scalar(select(Area).order_by(Area.id))
    price = db.get(ServicePrice, service.id)
    price.amount = Decimal(base) if base is not None else None
    price.includes_transport = included
    area.transport_fee = Decimal(fee) if fee is not None else None
    if override is not None:
        db.add(ServiceAreaPrice(service_id=service.id, area_id=area.id, amount=Decimal(override)))
    db.commit()
    catalog.invalidate()
    response = client.get("/api/v1/quote/", params={"service_id": service.id, "area_id": area.id})
    assert response.status_code == 200
    data = response.json()
    assert (data["price_status"], data["total"], data["transport_fee"]) == (status, total, transport)
    assert bool(data["note_ar"]) is note


def test_quote_and_category_updates(client, db, seeded, owner_headers):
    service = db.scalar(select(CareService).order_by(CareService.id))
    area = db.scalar(select(Area).order_by(Area.id))
    category = client.post("/api/v1/admin/categories/", headers=owner_headers, json={
        "slug": "test-category", "title_ar": "تصنيف تجريبي"
    })
    assert category.status_code == 201, category.text
    category_id = category.json()["id"]
    response = client.patch(f"/api/v1/admin/services/{service.id}", headers=owner_headers, json={
        "category_id": category_id, "default_duration_minutes": 45
    })
    assert response.status_code == 200, response.text
    assert response.json()["category_slug"] == "test-category"
    endpoint = f"/api/v1/admin/services/{service.id}/area-prices"
    response = client.put(endpoint, headers=owner_headers, json={
        "items": [{"area_id": area.id, "amount": "90.50"}]
    })
    assert response.status_code == 200, response.text
    quote = client.get("/api/v1/quote/", params={"service_id": service.id, "area_id": area.id}).json()
    assert quote["base_amount"] == "90.50"
    assert client.put(endpoint, headers=owner_headers, json={"items": []}).status_code == 200
    quote = client.get("/api/v1/quote/", params={"service_id": service.id, "area_id": area.id}).json()
    assert quote["price_status"] == "on_request"
    assert client.patch(f"/api/v1/admin/categories/{category_id}", headers=owner_headers,
                        json={"is_active": False}).status_code == 200
    assert client.get("/api/v1/service-categories/").json() == []
    assert client.get("/api/v1/quote/", params={"service_id": service.id, "area_id": 99999}).status_code == 404


def test_seed_is_additive_and_repeatable(db, seeded):
    original = db.scalar(select(CareService).where(CareService.slug == "injections-iv"))
    original.title_ar = "اسم محفوظ"
    db.get(ServicePrice, original.id).amount = Decimal("123")
    db.commit()
    seed_catalog(db)
    db.commit()
    counts = tuple(db.scalar(select(func.count()).select_from(model)) for model in (ServiceCategory, CareService))
    seed_catalog(db)
    db.commit()
    assert counts == tuple(db.scalar(select(func.count()).select_from(model)) for model in (ServiceCategory, CareService))
    assert original.title_ar == "اسم محفوظ"
    assert db.get(ServicePrice, original.id).amount == Decimal("123")
    nursing = db.scalar(select(CareService).where(CareService.slug == "home-nursing-24h"))
    assert nursing.default_duration_minutes is None
    for slug in ("vital-signs", "elderly-care", "post-op-care"):
        assert db.scalar(select(CareService).where(CareService.slug == slug)).category_id is None


def test_request_address_and_legacy_payload(client, db, seeded):
    legacy = client.post("/api/v1/requests/", json=request_payload())
    assert legacy.status_code == 201, legacy.text
    result = client.post("/api/v1/requests/", json=request_payload(
        phone="01012345679", address_details="شارع النيل", location_url="https://example.com/map"
    ))
    assert result.status_code == 201, result.text
    invalid = client.post("/api/v1/requests/", json=request_payload(
        phone="01012345670", location_url="http://example.com/map"
    ))
    assert invalid.status_code == 422
