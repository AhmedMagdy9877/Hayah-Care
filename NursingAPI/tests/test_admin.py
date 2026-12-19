from app.auth.models import AdminRole, AdminUser
from app.core.security import hash_password
from tests.conftest import request_payload

API = "/api/v1"
ADMIN = f"{API}/admin"


def _new_request(client, **overrides) -> int:
    r = client.post(f"{API}/requests/", json=request_payload(**overrides))
    assert r.status_code == 201, r.text
    # admin list is newest first
    return r.json()["public_id"]


def test_admin_users_requires_auth(client):
    r = client.get(f"{ADMIN}/users/")
    assert r.status_code == 401 and r.json()["error"] == "NOT_AUTHENTICATED"


def test_admin_users_allows_staff_and_only_returns_safe_fields(client, staff_headers, db):
    db.add(AdminUser(
        email="z@example.test", full_name="Zed User", role=AdminRole.admin,
        is_active=True, password_hash=hash_password("another-test-password")
    ))
    db.add(AdminUser(
        email="a@example.test", full_name="Ada User", role=AdminRole.staff,
        is_active=False, password_hash=hash_password("another-test-password")
    ))
    db.commit()

    r = client.get(f"{ADMIN}/users/", headers=staff_headers)
    assert r.status_code == 200
    users = r.json()
    assert [user["full_name"].casefold() for user in users] == sorted(
        user["full_name"].casefold() for user in users
    )
    assert all(set(user) == {"id", "full_name", "role", "is_active"} for user in users)
    assert any(user["full_name"] == "Ada User" and not user["is_active"] for user in users)


def test_change_password_wrong_same_and_success(client, owner_headers):
    endpoint = f"{API}/auth/change-password"
    wrong = client.post(endpoint, headers=owner_headers, json={
        "current_password": "wrong-password", "new_password": "new-secure-password"
    })
    assert wrong.status_code == 400 and wrong.json()["error"] == "WRONG_CURRENT_PASSWORD"

    same = client.post(endpoint, headers=owner_headers, json={
        "current_password": "secret-pass-123", "new_password": "secret-pass-123"
    })
    assert same.status_code == 422 and "new_password" in same.json()["fields"]

    changed = client.post(endpoint, headers=owner_headers, json={
        "current_password": "secret-pass-123", "new_password": "new-secure-password"
    })
    assert changed.status_code == 204 and not changed.content
    assert client.get(f"{API}/auth/me", headers=owner_headers).status_code == 200

    old_login = client.post(f"{API}/auth/login", data={
        "username": "owner@test.com", "password": "secret-pass-123"
    })
    new_login = client.post(f"{API}/auth/login", data={
        "username": "owner@test.com", "password": "new-secure-password"
    })
    assert old_login.status_code == 401 and new_login.status_code == 200


def test_change_password_rate_limit_per_admin(client, owner_headers):
    endpoint = f"{API}/auth/change-password"
    body = {"current_password": "wrong-password", "new_password": "new-secure-password"}
    responses = [client.post(endpoint, headers=owner_headers, json=body) for _ in range(5)]
    assert all(r.status_code == 400 for r in responses)
    limited = client.post(endpoint, headers=owner_headers, json=body)
    assert limited.status_code == 429
    assert limited.json()["error"] == "RATE_LIMIT_EXCEEDED"
    assert limited.json()["retry_after_seconds"] > 0


def test_auth_required_and_roles(client, seeded, owner_headers, staff_headers):
    # no token / garbage token
    r = client.get(f"{ADMIN}/requests/")
    assert r.status_code == 401 and r.json()["error"] == "NOT_AUTHENTICATED"
    assert client.get(f"{ADMIN}/requests/", headers={"Authorization": "Bearer x.y.z"}).status_code == 401

    # staff: can read requests, cannot touch the catalog
    assert client.get(f"{ADMIN}/requests/", headers=staff_headers).status_code == 200
    r = client.patch(f"{ADMIN}/services/1", json={"title_ar": "جديد"}, headers=staff_headers)
    assert r.status_code == 403 and r.json()["error"] == "PERMISSION_DENIED"

    # owner can
    r = client.patch(f"{ADMIN}/services/1", json={"title_ar": "الحقن (محدّث)"}, headers=owner_headers)
    assert r.status_code == 200 and r.json()["title_ar"] == "الحقن (محدّث)"


def test_login_failures(client, owner_headers):
    r = client.post(f"{API}/auth/login", data={"username": "owner@test.com", "password": "wrong"})
    assert r.status_code == 401 and r.json()["error"] == "INVALID_CREDENTIALS"
    r = client.post(f"{API}/auth/login", data={"username": "ghost@test.com", "password": "x"})
    assert r.status_code == 401
    me = client.get(f"{API}/auth/me", headers=owner_headers).json()
    assert me["role"] == "owner" and "password_hash" not in me


def test_status_flow_and_history(client, seeded, staff_headers):
    _new_request(client)

    r = client.patch(f"{ADMIN}/requests/1/status",
                     json={"status": "contacted", "note": "اتصلنا بالعميل"}, headers=staff_headers)
    assert r.status_code == 200 and r.json()["status"] == "contacted"

    # illegal: can't go back to 'new'
    r = client.patch(f"{ADMIN}/requests/1/status", json={"status": "new"}, headers=staff_headers)
    assert r.status_code == 409 and r.json()["error"] == "INVALID_STATUS_TRANSITION"

    client.patch(f"{ADMIN}/requests/1/status", json={"status": "confirmed"}, headers=staff_headers)
    client.patch(f"{ADMIN}/requests/1/status", json={"status": "completed"}, headers=staff_headers)

    # terminal status: nothing is allowed after 'completed'
    r = client.patch(f"{ADMIN}/requests/1/status", json={"status": "cancelled"}, headers=staff_headers)
    assert r.status_code == 409

    detail = client.get(f"{ADMIN}/requests/1", headers=staff_headers).json()
    assert [h["to_status"] for h in detail["history"]] == ["new", "contacted", "confirmed", "completed"]
    assert detail["history"][1]["note"] == "اتصلنا بالعميل"
    assert detail["history"][1]["changed_by"] is not None


def test_list_filter_search_paginate(client, seeded, staff_headers):
    _new_request(client, name="علي حسن", phone="01011111111")
    _new_request(client, name="منى سعيد", phone="01022222222", service_id=2)
    _new_request(client, name="علي كمال", phone="01033333333", service_id=2)
    client.patch(f"{ADMIN}/requests/1/status", json={"status": "contacted"}, headers=staff_headers)

    def q(**params):
        return client.get(f"{ADMIN}/requests/", params=params, headers=staff_headers).json()

    assert q()["total"] == 3
    assert q(status="contacted")["total"] == 1
    assert q(service_id=2)["total"] == 2
    assert q(search="علي")["total"] == 2
    assert q(search="0102222")["total"] == 1             # by phone
    page = q(page=1, page_size=2)
    assert len(page["items"]) == 2 and page["total_pages"] == 2
    assert q(sort_by="id", order="asc")["items"][0]["id"] == 1
    assert client.get(f"{ADMIN}/requests/", params={"sort_by": "password"},
                      headers=staff_headers).status_code == 422   # whitelist


def test_assign_schedule_and_final_price(client, seeded, owner_headers):
    _new_request(client)

    r = client.patch(f"{ADMIN}/requests/1", headers=owner_headers, json={
        "assigned_to": 1, "scheduled_at": "2030-01-01T10:00:00+02:00",
        "final_price": "200.00", "internal_notes": "ملاحظة"})
    assert r.status_code == 200
    assert r.json()["assigned_to"] == 1 and r.json()["final_price"] == "200.00"

    r = client.patch(f"{ADMIN}/requests/1", json={"assigned_to": 999}, headers=owner_headers)
    assert r.status_code == 404 and r.json()["error"] == "ADMIN_USER_NOT_FOUND"

    # null clears
    r = client.patch(f"{ADMIN}/requests/1", json={"assigned_to": None}, headers=owner_headers)
    assert r.json()["assigned_to"] is None


def test_price_update_invalidates_cache(client, seeded, owner_headers):
    assert client.get(f"{API}/services/").json()[0]["price"]["amount"] is None   # fills cache

    r = client.patch(f"{ADMIN}/services/1/price", headers=owner_headers,
                     json={"amount": "150.00", "includes_transport": True})
    assert r.status_code == 200

    price = client.get(f"{API}/services/").json()[0]["price"]
    assert price["amount"] == "150.00" and price["includes_transport"] is True

    # {"amount": null} => back to "يُضاف السعر"
    client.patch(f"{ADMIN}/services/1/price", json={"amount": None}, headers=owner_headers)
    assert client.get(f"{API}/services/").json()[0]["price"]["amount"] is None

    r = client.patch(f"{ADMIN}/services/1/price", json={"amount": "-5"}, headers=owner_headers)
    assert r.status_code == 422


def test_create_service_and_duplicate_slug(client, seeded, owner_headers):
    body = {"slug": "physio", "title_ar": "علاج طبيعي", "price": {"amount": "300", "unit": "visit"}}
    r = client.post(f"{ADMIN}/services/", json=body, headers=owner_headers)
    assert r.status_code == 201 and r.json()["price"]["amount"] == "300.00"
    assert client.post(f"{ADMIN}/services/", json=body, headers=owner_headers).status_code == 409
    assert client.post(f"{ADMIN}/services/", headers=owner_headers,
                       json={"slug": "Bad Slug", "title_ar": "x"}).status_code == 422


def test_site_settings_admin(client, seeded, owner_headers):
    # rebrand (the logo/name WILL change): one PATCH, no code change
    r = client.patch(f"{ADMIN}/site/", headers=owner_headers, json={
        "brand_name_ar": "حياة كير", "brand_name_en": "Hayah Care",
        "tagline_ar": "الرعاية لحد باب بيتك", "whatsapp_number": "+20 101 234 5678"})
    assert r.status_code == 200
    assert client.get(f"{API}/site/").json()["brand_name_en"] == "Hayah Care"   # cache invalidated
    assert r.json()["whatsapp_number"] == "201012345678"                       # normalised for wa.me

    r = client.patch(f"{ADMIN}/site/", json={"primary_color": "red"}, headers=owner_headers)
    assert r.status_code == 422

    r = client.put(f"{ADMIN}/site/steps", headers=owner_headers,
                   json={"steps": [{"title": "أ"}, {"title": "ب"}]})
    assert [s["step_number"] for s in r.json()["steps"]] == [1, 2]   # unique(site, step_number) not violated
    r = client.put(f"{ADMIN}/site/trust-items", headers=owner_headers,
                   json={"items": [{"title": "واحد"}]})
    assert len(r.json()["trust_items"]) == 1


def test_stats(client, seeded, staff_headers):
    _new_request(client, phone="01011111111")
    _new_request(client, phone="01022222222", service_id=3)
    client.patch(f"{ADMIN}/requests/1/status", json={"status": "contacted"}, headers=staff_headers)

    s = client.get(f"{ADMIN}/requests/stats", headers=staff_headers).json()
    assert s["total"] == 2
    assert s["by_status"]["new"] == 1 and s["by_status"]["contacted"] == 1
    assert s["by_status"]["completed"] == 0                       # zero-filled
    assert len(s["by_service"]) == 8                              # outer join keeps empty services
    assert s["by_service"][0]["count"] == 1


def test_health_and_request_id(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": True, "redis": True}
    assert "x-request-id" in r.headers
