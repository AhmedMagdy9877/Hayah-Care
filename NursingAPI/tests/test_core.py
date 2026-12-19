from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.core.rate_limit import hit
from app.core.redis import redis_client
from app.main import create_app

API = "/api/v1"


def _production_settings(**overrides):
    values = {
        "_env_file": None,
        "DATABASE_URL": "postgresql+psycopg://test:test@127.0.0.1/test_db",
        "SECRET_KEY": "q" * 48,
        "ENVIRONMENT": "production",
        "CORS_ORIGINS": "https://preview.example",
    }
    values.update(overrides)
    return Settings(**values)


def test_production_rejects_placeholder_secrets():
    for key in (
        "change-me-" + "x" * 40,
        "generate-a-random-" + "x" * 40,
        "your_" + "x" * 40,
    ):
        with pytest.raises(ValidationError):
            _production_settings(SECRET_KEY=key)


@pytest.mark.parametrize("origin", [
    "http://preview.example",
    "https://localhost:3000",
    "https://127.0.0.1:3000",
    "https://*.example.com",
])
def test_production_rejects_unsafe_cors_origins(origin):
    with pytest.raises(ValidationError):
        _production_settings(CORS_ORIGINS=origin)


def test_production_hides_api_documentation():
    app = create_app(_production_settings())
    with TestClient(app) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404


def _token(**claims) -> str:
    now = datetime.now(timezone.utc)
    payload = {"iat": now, "exp": now + timedelta(minutes=5), **claims}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def test_forged_tokens_are_401_not_500(client):
    # validly SIGNED token whose subject is not a number
    for bad in (_token(sub="abc"), _token(sub=""), _token(), "not.a.jwt"):
        r = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {bad}"})
        assert r.status_code == 401, bad
        assert r.json()["error"] == "NOT_AUTHENTICATED"

    # expired
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.SECRET_KEY, algorithm="HS256")
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401

    # signed with another key
    other = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                       "x" * 40, algorithm="HS256")
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {other}"}).status_code == 401


def test_required_site_fields_cannot_be_nulled(client, seeded, owner_headers):
    r = client.patch(f"{API}/admin/site/", headers=owner_headers, json={
        "brand_name_ar": None, "service_city": None, "primary_color": None})
    assert r.status_code == 200                      # no IntegrityError / 500
    assert r.json()["brand_name_ar"] == "حياة كير"
    assert r.json()["service_city"] == "الفيوم"

    r = client.patch(f"{API}/admin/site/", headers=owner_headers, json={"brand_name_ar": ""})
    assert r.status_code == 422                      # empty string rejected too

    # nullable fields CAN be cleared
    r = client.patch(f"{API}/admin/site/", headers=owner_headers, json={"tagline_ar": "x"})
    r = client.patch(f"{API}/admin/site/", headers=owner_headers, json={"tagline_ar": None})
    assert r.json()["tagline_ar"] is None


def test_retry_after_is_always_positive_and_ttl_self_heals():
    redis_client.set("rl:broken", 100)               # a counter with NO expiry
    assert redis_client.ttl("rl:broken") == -1

    allowed, retry_after = hit("rl:broken", 5, 60)

    assert allowed is False and retry_after >= 1
    assert redis_client.ttl("rl:broken") > 0         # healed: can't block forever


def test_cors_preflight(client):
    r = client.options(
        f"{API}/requests/",
        headers={"Origin": "http://localhost:3000",
                 "Access-Control-Request-Method": "POST",
                 "Access-Control-Request-Headers": "content-type"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"

    r = client.options(
        f"{API}/requests/",
        headers={"Origin": "http://evil.example",
                 "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers


def test_validation_errors_use_our_format_per_field(client, seeded):
    secret_phone = "123-secret"
    r = client.post(f"{API}/requests/", json={
        "name": "م", "phone": secret_phone, "service_id": 1,
        "area_text": "", "consent": False})

    assert r.status_code == 422
    body = r.json()
    assert body["error"] == "VALIDATION_ERROR" and body["request_id"]
    assert set(body["fields"]) == {"name", "phone", "area_text", "consent"}
    assert body["fields"]["phone"] == "رقم الموبايل غير صحيح"          # Arabic, no "Value error," prefix
    assert body["fields"]["consent"] == "الموافقة على استخدام البيانات مطلوبة"
    assert secret_phone not in r.text                                  # input is never echoed back

    # query-param errors use the same shape
    r = client.get(f"{API}/admin/requests/?page=0")
    assert r.status_code in (401, 422)
