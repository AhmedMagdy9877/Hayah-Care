"""
Tests run against a REAL PostgreSQL + Redis (no mocks), so constraints,
transactions and rate limits behave exactly like production.

Run with env vars pointing to a *test* database and a separate Redis db:

    DATABASE_URL=postgresql+psycopg://postgres:pw@localhost:5432/nursing_test
    REDIS_URL=redis://localhost:6379/15
    pytest
"""
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.auth.models import AdminRole, AdminUser
from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.redis import redis_client
from app.core.security import hash_password
from app.main import app
from scripts.seed import seed

# SAFETY: this suite TRUNCATEs every table and FLUSHes Redis.
if "test" not in (make_url(settings.DATABASE_URL).database or ""):
    pytest.exit("Refusing to run: DATABASE_URL must point to a *test* database", 2)
if redis_client.connection_pool.connection_kwargs.get("db") != 15:
    pytest.exit("Refusing to run: REDIS_URL must point to Redis DB 15", 2)

PASSWORD = "secret-pass-123"


@pytest.fixture(scope="session", autouse=True)
def migrate():
    # also proves the migrations really build the whole schema
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean():
    with engine.begin() as conn:
        conn.execute(text(
            "TRUNCATE request_status_history, service_requests, customers, "
            "service_prices, services, areas, trust_items, process_steps, "
            "site_settings, admin_users, service_categories, staff_members, "
            "care_patients, care_accounts RESTART IDENTITY CASCADE"
        ))
    redis_client.flushdb()
    yield


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def seeded(db):
    seed(db)
    db.commit()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _make_admin(db, email: str, role: AdminRole):
    db.add(AdminUser(
        email=email,
        full_name=email.split("@")[0],
        role=role,
        password_hash=hash_password(PASSWORD)
    ))
    db.commit()


def _login(client, email: str) -> dict:
    r = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": PASSWORD}
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def owner_headers(client, db):
    _make_admin(db, "owner@test.com", AdminRole.owner)
    return _login(client, "owner@test.com")


@pytest.fixture
def staff_headers(client, db):
    _make_admin(db, "staff@test.com", AdminRole.staff)
    return _login(client, "staff@test.com")


def request_payload(**overrides) -> dict:
    data = {
        "name": "محمد أحمد",
        "phone": "01012345678",
        "service_id": 1,
        "area_text": "بندر الفيوم",
        "consent": True,
    }
    data.update(overrides)
    return data
