from datetime import datetime, timezone
from unittest.mock import MagicMock

from sqlalchemy import func, select

from app.core.config import settings
from app.customers.models import Customer
from app.service_requests import notifications
from app.service_requests.models import RequestStatusHistory, ServiceRequest
from tests.conftest import request_payload

API = "/api/v1"


def test_site_and_services_and_areas(client, seeded):
    site = client.get(f"{API}/site/").json()
    assert site["brand_name_en"] == "Hayah Care"
    assert [i["title"] for i in site["trust_items"]][0] == "داخل الفيوم"
    assert [s["step_number"] for s in site["steps"]] == [1, 2, 3]

    services = client.get(f"{API}/services/").json()
    assert len(services) == 8
    # price not decided yet => null amount, but the unit is already known
    assert services[0]["price"]["amount"] is None
    by_slug = {s["slug"]: s for s in services}
    assert by_slug["elderly-care"]["price"]["unit"] == "shift"
    assert by_slug["home-nursing-24h"]["price"]["unit"] == "day"

    assert client.get(f"{API}/services/wound-dressing").status_code == 200
    assert client.get(f"{API}/services/nope").json()["error"] == "SERVICE_NOT_FOUND"
    assert len(client.get(f"{API}/areas/").json()) == 6


def test_create_request_ok(client, seeded, db):
    # messy but valid input: +20, spaces, Arabic digits in the date-free fields
    r = client.post(f"{API}/requests/", json=request_payload(
        phone="+20 101 234 5678", preferred_time="morning", details=""
    ))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "new" and "public_id" in body

    customer = db.scalars(select(Customer)).one()
    assert customer.phone == "01012345678"          # normalised

    req = db.scalars(select(ServiceRequest)).one()
    assert req.service_title_snapshot == "الحقن والمحاليل"
    assert req.details is None                      # "" -> NULL
    history = db.scalars(select(RequestStatusHistory)).all()
    assert len(history) == 1 and history[0].from_status is None


def test_arabic_digits_phone(client, seeded):
    r = client.post(f"{API}/requests/", json=request_payload(phone="٠١٠١٢٣٤٥٦٧٨"))
    assert r.status_code == 201


def test_validation(client, seeded):
    assert client.post(f"{API}/requests/", json=request_payload(consent=False)).status_code == 422
    assert client.post(f"{API}/requests/", json=request_payload(phone="12345")).status_code == 422
    assert client.post(f"{API}/requests/", json=request_payload(preferred_date="2000-01-01")).status_code == 422
    assert client.post(f"{API}/requests/", json=request_payload(details="x" * 501)).status_code == 422


def test_unknown_and_inactive_service(client, seeded, owner_headers):
    r = client.post(f"{API}/requests/", json=request_payload(service_id=999))
    assert r.status_code == 404 and r.json()["error"] == "SERVICE_NOT_FOUND"

    client.patch(f"{API}/admin/services/1", json={"is_active": False}, headers=owner_headers)
    r = client.post(f"{API}/requests/", json=request_payload(service_id=1))
    assert r.status_code == 409 and r.json()["error"] == "SERVICE_NOT_AVAILABLE"
    # and it disappears from the public list
    assert len(client.get(f"{API}/services/").json()) == 7


def test_same_phone_reuses_customer(client, seeded, db):
    for _ in range(2):
        assert client.post(f"{API}/requests/", json=request_payload()).status_code == 201
    assert db.scalar(select(func.count()).select_from(Customer)) == 1
    assert db.scalar(select(func.count()).select_from(ServiceRequest)) == 2


def test_rate_limit_per_ip(client, seeded):
    for i in range(5):
        r = client.post(f"{API}/requests/", json=request_payload(phone=f"0101234567{i}"))
        assert r.status_code == 201
    r = client.post(f"{API}/requests/", json=request_payload(phone="01099999999"))
    assert r.status_code == 429
    assert r.json()["error"] == "RATE_LIMIT_EXCEEDED"
    assert int(r.headers["Retry-After"]) > 0


def test_rate_limit_per_phone(client, seeded):
    codes = [
        client.post(f"{API}/requests/", json=request_payload()).status_code
        for _ in range(4)
    ]
    assert codes == [201, 201, 201, 429]


def test_snapshot_survives_price_change(client, seeded, owner_headers, db):
    client.patch(f"{API}/admin/services/1/price", json={"amount": "150.00"}, headers=owner_headers)
    client.post(f"{API}/requests/", json=request_payload())
    client.patch(f"{API}/admin/services/1/price", json={"amount": "999.00"}, headers=owner_headers)

    req = db.scalars(select(ServiceRequest)).one()
    assert str(req.price_amount_snapshot) == "150.00"


def _configure_email(monkeypatch, hit_result=(True, 0)):
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USER", "sender@example.test")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "smtp-test-secret")
    monkeypatch.setattr(settings, "SMTP_FROM", "sender@example.test")
    monkeypatch.setattr(settings, "SMTP_STARTTLS", True)
    monkeypatch.setattr(settings, "NOTIFY_EMAIL_TO", "admin@example.test")
    monkeypatch.setattr(settings, "ADMIN_DASHBOARD_URL", "https://preview.example/admin.html")
    monkeypatch.setattr(settings, "NOTIFY_MAX_PER_HOUR", 20)
    monkeypatch.setattr(notifications, "hit", lambda *args: hit_result)


def test_request_email_is_off_by_default(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", None)
    monkeypatch.setattr(settings, "NOTIFY_EMAIL_TO", None)
    smtp = MagicMock()
    monkeypatch.setattr(notifications.smtplib, "SMTP", smtp)

    notifications.send_new_request_email("خدمة", "منطقة", datetime.now(timezone.utc))

    smtp.assert_not_called()


def test_request_email_sends_only_limited_request_data(client, seeded, monkeypatch):
    _configure_email(monkeypatch)
    smtp_client = MagicMock()
    smtp_client.__enter__.return_value = smtp_client
    smtp_factory = MagicMock(return_value=smtp_client)
    monkeypatch.setattr(notifications.smtplib, "SMTP", smtp_factory)

    response = client.post(f"{API}/requests/", json=request_payload(
        name="اسم خاص لا يرسل", phone="01012345678", area_text="بندر الفيوم",
        details="ملاحظة طبية خاصة لا ترسل"
    ))

    assert response.status_code == 201
    smtp_factory.assert_called_once_with("smtp.example.test", 587, timeout=10)
    smtp_client.starttls.assert_called_once()
    smtp_client.login.assert_called_once_with("sender@example.test", "smtp-test-secret")
    message = smtp_client.send_message.call_args.args[0]
    content = message.get_content()
    assert "الحقن والمحاليل" in content
    assert "بندر الفيوم" in content
    assert "https://preview.example/admin.html" in content
    assert "اسم خاص لا يرسل" not in content
    assert "01012345678" not in content
    assert "ملاحظة طبية خاصة لا ترسل" not in content


def test_request_email_failure_does_not_change_success_response(client, seeded, monkeypatch):
    _configure_email(monkeypatch)
    smtp_context = MagicMock()
    smtp_context.__enter__.side_effect = OSError("smtp test failure")
    monkeypatch.setattr(notifications.smtplib, "SMTP", MagicMock(return_value=smtp_context))

    response = client.post(f"{API}/requests/", json=request_payload())

    assert response.status_code == 201


def test_request_email_is_throttled(client, seeded, monkeypatch):
    _configure_email(monkeypatch, hit_result=(False, 3600))
    smtp_factory = MagicMock()
    monkeypatch.setattr(notifications.smtplib, "SMTP", smtp_factory)

    response = client.post(f"{API}/requests/", json=request_payload())

    assert response.status_code == 201
    smtp_factory.assert_not_called()
