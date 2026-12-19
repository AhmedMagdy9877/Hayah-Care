from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.areas.models import Area
from app.care_services.models import CareService
from app.service_requests.models import ServiceRequest
from app.staff import service as staff
from tests.conftest import request_payload

CAIRO = ZoneInfo("Africa/Cairo")
MONDAY = datetime(2026, 12, 21, 10, 30, tzinfo=CAIRO)


def make_staff(client, headers, **overrides):
    data = {"kind": "nurse", "full_name": "اسم داخلي", "display_name": "أ. سارة",
            "specialty": "تمريض منزلي", "is_verified": True, "consent_confirmed": True,
            "is_public": True}
    data.update(overrides)
    response = client.post("/api/v1/admin/staff/", headers=headers, json=data)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_staff_profile_and_availability(client, db, seeded, owner_headers, monkeypatch):
    monkeypatch.setattr(staff, "now_local", lambda: MONDAY)
    service = db.scalar(select(CareService).order_by(CareService.id))
    area = db.scalar(select(Area).order_by(Area.id))
    staff_id = make_staff(client, owner_headers, bio_ar="نبذة عامة", years_experience=5)
    base = f"/api/v1/admin/staff/{staff_id}"
    assert client.put(base + "/services", headers=owner_headers, json=[service.id]).status_code == 200
    assert client.put(base + "/areas", headers=owner_headers, json=[area.id]).status_code == 200
    assert client.put(base + "/credentials", headers=owner_headers, json=[
        {"title": "تمريض", "institution": "معهد", "year": 2020}
    ]).status_code == 200
    slots = [{"weekday": 1, "start_time": "09:00", "end_time": "12:00"}]
    assert client.put(base + "/availability", headers=owner_headers, json=slots).status_code == 200
    response = client.get("/api/v1/staff/", params={"service_id": service.id, "area_id": area.id, "available": "now"})
    assert response.status_code == 200, response.text
    assert [p["id"] for p in response.json()] == [staff_id]
    detail = client.get(f"/api/v1/staff/{staff_id}").json()
    assert detail["credentials"][0]["title"] == "تمريض"
    assert detail["available_now"] is True
    time_off = client.post(base + "/time-off", headers=owner_headers, json={
        "starts_at": "2026-12-21T10:00:00+02:00", "ends_at": "2026-12-21T11:00:00+02:00"
    })
    assert time_off.status_code == 201, time_off.text
    assert client.get("/api/v1/staff/", params={"service_id": service.id, "available": "now"}).json() == []
    assert client.delete(base + "/time-off/" + str(time_off.json()["id"]), headers=owner_headers).status_code == 204
    result = client.post("/api/v1/requests/", json=request_payload(preferred_staff_id=staff_id))
    assert result.status_code == 201, result.text
    request_id = db.scalar(select(ServiceRequest.id))
    request = client.get(f"/api/v1/admin/requests/{request_id}", headers=owner_headers).json()
    assert request["preferred_staff"]["id"] == staff_id


def test_publication_and_slot_rules(client, seeded, owner_headers):
    response = client.post("/api/v1/admin/staff/", headers=owner_headers, json={
        "kind": "doctor", "full_name": "اسم داخلي", "display_name": "طبيب", "is_public": True
    })
    assert response.status_code == 409
    staff_id = make_staff(client, owner_headers, is_public=False, is_verified=False, consent_confirmed=False)
    assert client.get(f"/api/v1/staff/{staff_id}").status_code == 404
    base = f"/api/v1/admin/staff/{staff_id}"
    response = client.patch(base, headers=owner_headers, json={
        "is_verified": True, "consent_confirmed": True, "is_public": True
    })
    assert response.status_code == 200, response.text
    overlap = client.put(base + "/availability", headers=owner_headers, json=[
        {"weekday": 6, "start_time": "09:00", "end_time": "12:00"},
        {"weekday": 6, "start_time": "11:00", "end_time": "13:00"}
    ])
    assert overlap.status_code == 422
    invalid = client.post("/api/v1/requests/", json=request_payload(preferred_staff_id=staff_id))
    assert invalid.status_code == 422


def test_cairo_slot_boundaries(db):
    from app.staff.models import StaffAvailability, StaffMember
    person = StaffMember(kind="nurse", full_name="x", display_name="y", is_active=True,
                         is_verified=True, is_public=True, consent_recorded_at=MONDAY)
    person.availability = [StaffAvailability(weekday=1, start_time=datetime.strptime("10:00", "%H:%M").time(),
                                           end_time=datetime.strptime("11:00", "%H:%M").time())]
    assert staff.available_at(person, MONDAY)
    assert not staff.available_at(person, MONDAY.replace(hour=11, minute=0))
    assert staff.available_at(person, MONDAY.astimezone(ZoneInfo("UTC")))
