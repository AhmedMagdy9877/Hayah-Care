from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta
from threading import Barrier
from zoneinfo import ZoneInfo

from sqlalchemy import event, select

from app.care_services.models import CareService
from app.core.database import SessionLocal
from app.core.domain_errors import DomainError
from app.scheduling import service as scheduling
from app.service_requests.models import RequestStatus, ServiceRequest
from app.staff.models import StaffAvailability, StaffMember
from app.staff import service as staff_service
from tests.conftest import request_payload

CAIRO = ZoneInfo("Africa/Cairo")
DAY = date(2026, 12, 21)
START = datetime(2026, 12, 21, 10, 0, tzinfo=CAIRO)


def setup_staff(db):
    service = db.scalar(select(CareService).order_by(CareService.id))
    member = StaffMember(kind="nurse", full_name="اسم داخلي", display_name="سارة",
                         is_active=True, is_verified=True, is_public=True, consent_recorded_at=START)
    member.services = [service]
    member.availability = [StaffAvailability(weekday=1, start_time=time(9), end_time=time(17))]
    db.add(member)
    db.commit()
    return member.id, service.id


def make_request(client, db, headers, number, service_id):
    response = client.post("/api/v1/requests/", json=request_payload(
        phone=f"01012345{number:03d}", service_id=service_id
    ))
    assert response.status_code == 201, response.text
    request_id = db.scalar(select(ServiceRequest.id).order_by(ServiceRequest.id.desc()))
    response = client.patch(f"/api/v1/admin/requests/{request_id}/status", headers=headers,
                            json={"status": "confirmed"})
    assert response.status_code == 200, response.text
    return request_id


def test_assignment_conflicts_and_schedule(client, db, seeded, owner_headers, monkeypatch):
    staff_id, service_id = setup_staff(db)
    first = make_request(client, db, owner_headers, 1, service_id)
    second = make_request(client, db, owner_headers, 2, service_id)
    third = make_request(client, db, owner_headers, 3, service_id)

    def assign(request_id, at, **extra):
        return client.patch(f"/api/v1/admin/requests/{request_id}/assignment", headers=owner_headers, json={
            "staff_id": staff_id, "scheduled_at": at.isoformat(), "duration_minutes": 60, **extra
        })

    assert assign(first, START).status_code == 200
    assert assign(second, START + timedelta(hours=1)).status_code == 200
    assert assign(first, START).status_code == 200  # excludes itself
    conflict = assign(third, START + timedelta(minutes=30))
    assert conflict.status_code == 409
    assert {c["request_id"] for c in conflict.json()["conflicts"]} == {first, second}
    response = client.patch(f"/api/v1/admin/requests/{third}/assignment/override", headers=owner_headers, json={
        "staff_id": staff_id, "scheduled_at": (START + timedelta(minutes=30)).isoformat(),
        "duration_minutes": 60, "override": True, "override_reason": "قرار إداري"
    })
    assert response.status_code == 200, response.text
    assert any("قرار إداري" in (h["note"] or "") for h in response.json()["history"])
    unavailable = assign(first, START.replace(hour=18))
    assert unavailable.status_code == 409 and unavailable.json()["error"] == "STAFF_UNAVAILABLE"
    schedule = client.get("/api/v1/admin/schedule/", headers=owner_headers, params={
        "date_from": DAY.isoformat(), "date_to": DAY.isoformat()
    })
    assert schedule.status_code == 200
    assert [v["request_id"] for v in schedule.json()["days"][0]["visits"]] == [first, third, second]
    monkeypatch.setattr(staff_service, "now_local", lambda: START + timedelta(minutes=10))
    assert client.get("/api/v1/staff/", params={"service_id": service_id, "available": "now"}).json() == []
    slots = client.get(f"/api/v1/admin/staff/{staff_id}/free-slots/", headers=owner_headers, params={
        "date": DAY.isoformat(), "service_id": service_id
    })
    assert slots.status_code == 200
    assert START.isoformat() not in slots.json()


def test_simultaneous_confirmed_assignments(client, db, seeded, owner_headers):
    staff_id, service_id = setup_staff(db)
    ids = [make_request(client, db, owner_headers, n, service_id) for n in (1, 2)]
    barrier = Barrier(2)

    def attempt(request_id):
        with SessionLocal() as session:
            barrier.wait(timeout=10)
            try:
                scheduling.assign(session, request_id, {
                    "staff_id": staff_id, "scheduled_at": START, "duration_minutes": 60
                }, admin_id=1)
                return "assigned"
            except DomainError as error:
                return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ids))
    assert sorted(results) == ["STAFF_CONFLICT", "assigned"]


def test_schedule_query_count_and_cairo_days(db, seeded):
    staff_id, service_id = setup_staff(db)
    from app.customers.models import Customer
    customer = Customer(phone="01012345678", full_name="اسم")
    db.add(customer)
    db.flush()

    def add(n):
        db.add_all(ServiceRequest(customer_id=customer.id, requester_name="اسم", service_id=service_id,
            service_title_snapshot="خدمة", area_text="الفيوم", consent_accepted=True,
            staff_id=staff_id, scheduled_at=START.replace(hour=23, minute=45) + timedelta(minutes=i),
            duration_minutes=60, status=RequestStatus.confirmed) for i in range(n))
        db.commit()

    def count_queries():
        count = []
        def before(*args):
            count.append(1)
        engine = db.get_bind()
        db.expunge_all()
        event.listen(engine, "before_cursor_execute", before)
        try:
            result = scheduling.schedule(db, DAY, DAY + timedelta(days=1))
        finally:
            event.remove(engine, "before_cursor_execute", before)
        return len(count), result

    add(5)
    small, days = count_queries()
    add(95)
    large, _ = count_queries()
    assert small == large
    assert len(days["days"][0]["visits"]) == 5
    assert days["days"][1]["visits"] == []


def test_cross_midnight_and_duration():
    starts = START.replace(hour=23, minute=45)
    assert scheduling.end_at(starts, 30).astimezone(CAIRO).date() == DAY + timedelta(days=1)
    assert scheduling.effective_duration(None, None) == 60
    assert scheduling.effective_duration(30, 45) == 30
    assert not scheduling.overlaps(starts, starts + timedelta(minutes=30),
                                   starts + timedelta(minutes=30), starts + timedelta(hours=1))
