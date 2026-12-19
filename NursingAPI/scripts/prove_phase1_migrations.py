"""Exercise Phase 1 migrations on a fresh, disposable proof database only."""
import subprocess
import sys

from sqlalchemy import inspect, text

from app.core.database import engine

EXPECTED_DATABASE = "hayah_phase1_upgrade_test"
BASELINE = "8f2d1c7a9b40"
CATALOG = "a1c4e7b20910"
STAFF = "b2d5f8c31020"
SCHEDULE = "c3e6a9d42130"


def migrate(*args: str) -> None:
    print("alembic", *args, flush=True)
    subprocess.run([sys.executable, "-m", "alembic", *args], check=True)


def snapshot():
    queries = (
        "SELECT slug, title_ar, is_active FROM services ORDER BY id",
        "SELECT name_ar, transport_fee FROM areas ORDER BY id",
        "SELECT amount, unit FROM service_prices ORDER BY service_id",
        "SELECT phone, full_name FROM customers ORDER BY id",
        "SELECT requester_name, service_title_snapshot, price_amount_snapshot, "
        "area_text, status FROM service_requests ORDER BY id",
        "SELECT to_status FROM request_status_history ORDER BY id",
        "SELECT brand_name_ar, brand_name_en FROM site_settings ORDER BY id",
        "SELECT email, full_name, role, is_active FROM admin_users ORDER BY id",
    )
    with engine.connect() as connection:
        return tuple(tuple(connection.execute(text(query)).all()) for query in queries)


def main() -> None:
    with engine.connect() as connection:
        database = connection.scalar(text("SELECT current_database()"))
    if database != EXPECTED_DATABASE or inspect(engine).get_table_names():
        raise SystemExit("Use a new, empty hayah_phase1_upgrade_test database.")

    migrate("upgrade", BASELINE)
    with engine.begin() as connection:
        service = connection.scalar(text(
            "INSERT INTO services (slug, title_ar) VALUES (:slug, :title) RETURNING id"
        ), {"slug": "proof-service", "title": "خدمة تجريبية"})
        area = connection.scalar(text(
            "INSERT INTO areas (name_ar, transport_fee) VALUES (:name, 12) RETURNING id"
        ), {"name": "منطقة تجريبية"})
        customer = connection.scalar(text(
            "INSERT INTO customers (phone, full_name) VALUES (:phone, :name) RETURNING id"
        ), {"phone": "01012345678", "name": "عميل تجريبي"})
        connection.execute(text(
            "INSERT INTO service_prices (service_id, amount) VALUES (:service, 123)"
        ), {"service": service})
        request = connection.scalar(text(
            "INSERT INTO service_requests (customer_id, requester_name, service_id, "
            "service_title_snapshot, price_amount_snapshot, price_unit_snapshot, area_id, "
            "area_text, consent_accepted) VALUES (:customer, :name, :service, :title, "
            "123, 'visit', :area, :area_name, true) RETURNING id"
        ), {"customer": customer, "name": "عميل تجريبي", "service": service,
            "title": "خدمة تجريبية", "area": area, "area_name": "منطقة تجريبية"})
        connection.execute(text(
            "INSERT INTO request_status_history (request_id, to_status) VALUES (:request, 'new')"
        ), {"request": request})
        connection.execute(text(
            "INSERT INTO site_settings (id, brand_name_ar, brand_name_en) "
            "VALUES (1, 'حياة كير', 'Hayah Care')"
        ))
        connection.execute(text(
            "INSERT INTO admin_users (email, password_hash, full_name, role) "
            "VALUES ('proof@example.test', 'fixture-only', 'حساب تجريبي', 'owner')"
        ))
    original = snapshot()
    print("Synthetic baseline row counts:", [len(rows) for rows in original], flush=True)
    for action, revision in (
        ("upgrade", CATALOG), ("upgrade", STAFF), ("upgrade", SCHEDULE),
        ("downgrade", STAFF), ("upgrade", SCHEDULE),
        ("downgrade", CATALOG), ("upgrade", STAFF),
        ("downgrade", BASELINE), ("upgrade", CATALOG), ("upgrade", "head"),
    ):
        migrate(action, revision)
        if snapshot() != original:
            raise RuntimeError(f"Baseline data changed after {action} {revision}")
    migrate("check")
    print("Phase 1 migration round trips preserved all synthetic baseline rows.")


if __name__ == "__main__":
    main()
