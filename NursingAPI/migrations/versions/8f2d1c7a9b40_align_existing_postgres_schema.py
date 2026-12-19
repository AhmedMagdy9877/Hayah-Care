"""Align the migration schema with the installed PostgreSQL schema.

The existing Nursing_Zone database was created with TEXT columns and its
original index/constraint names before revision 675c7de29074 was stamped.
Fresh installs need the same final shape, while already-correct databases
must pass through this migration without rebuilding or rewriting their data.
"""

from alembic import op
import sqlalchemy as sa


revision = "8f2d1c7a9b40"
down_revision = "675c7de29074"
branch_labels = None
depends_on = None


TEXT_COLUMNS = {
    "admin_users": {
        "email": 255,
        "password_hash": 255,
        "full_name": 150,
    },
    "areas": {"name_ar": 100, "governorate": 100},
    "customers": {"phone": 11, "full_name": 100},
    "process_steps": {"title": 150},
    "service_requests": {
        "requester_name": 100,
        "service_title_snapshot": 150,
        "area_text": 100,
        "consent_text_version": 30,
    },
    "services": {"slug": 80, "title_ar": 150, "icon": 50},
    "site_settings": {
        "brand_name_ar": 100,
        "brand_name_en": 100,
        "tagline_ar": 200,
        "primary_color": 7,
        "secondary_color": 7,
        "background_color": 7,
        "whatsapp_number": 15,
        "phone": 30,
        "working_hours": 200,
        "hero_eyebrow": 200,
        "hero_title": 300,
        "service_city": 100,
        "footer_text": 300,
    },
    "trust_items": {"icon": 50, "title": 150, "subtitle": 300},
}

CONSTRAINT_RENAMES = {
    ("areas", "uq_areas_name_ar"): "areas_name_ar_key",
    ("customers", "uq_customers_phone"): "customers_phone_key",
    ("process_steps", "uq_process_steps_site_step"):
        "process_steps_site_id_step_number_key",
    ("service_requests", "uq_service_requests_public_id"):
        "service_requests_public_id_key",
    ("services", "uq_services_slug"): "services_slug_key",
}

INDEX_RENAMES = {
    ("services", "ix_services_active_sort"): "idx_services_active_order",
    ("service_requests", "ix_requests_status_created"):
        "idx_requests_status_created",
    ("service_requests", "ix_requests_customer"): "idx_requests_customer",
    ("service_requests", "ix_requests_service"): "idx_requests_service",
    ("service_requests", "ix_requests_assigned"): "idx_requests_assigned",
    ("service_requests", "ix_requests_scheduled"): "idx_requests_scheduled",
    ("request_status_history", "ix_status_history_request"):
        "idx_status_history_request",
}


def _constraint_exists(table: str, name: str) -> bool:
    return bool(op.get_bind().execute(sa.text(
        """
        SELECT EXISTS (
            SELECT 1
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE n.nspname = 'public' AND t.relname = :table AND c.conname = :name
        )
        """
    ), {"table": table, "name": name}).scalar_one())


def _index_exists(name: str) -> bool:
    return bool(op.get_bind().execute(sa.text(
        """
        SELECT EXISTS (
            SELECT 1
            FROM pg_class i
            JOIN pg_namespace n ON n.oid = i.relnamespace
            WHERE n.nspname = 'public' AND i.relname = :name AND i.relkind = 'i'
        )
        """
    ), {"name": name}).scalar_one())


def _rename_constraint(table: str, old: str, new: str) -> None:
    has_old = _constraint_exists(table, old)
    has_new = _constraint_exists(table, new)
    if has_old and has_new:
        raise RuntimeError(f"Both constraint names exist on {table}; refusing to guess")
    if has_old:
        op.execute(sa.text(
            f'ALTER TABLE "{table}" RENAME CONSTRAINT "{old}" TO "{new}"'
        ))


def _rename_index(old: str, new: str) -> None:
    has_old = _index_exists(old)
    has_new = _index_exists(new)
    if has_old and has_new:
        raise RuntimeError("Both index names exist; refusing to guess")
    if has_old:
        op.execute(sa.text(f'ALTER INDEX public."{old}" RENAME TO "{new}"'))


def _make_text() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table, columns in TEXT_COLUMNS.items():
        actual = {column["name"]: column for column in inspector.get_columns(table)}
        for name in columns:
            column = actual[name]
            if getattr(column["type"], "length", None) is not None:
                op.alter_column(
                    table,
                    name,
                    existing_type=column["type"],
                    type_=sa.Text(),
                    existing_nullable=column["nullable"],
                    postgresql_using=f'"{name}"::text',
                )


def _make_varchar() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table, columns in TEXT_COLUMNS.items():
        actual = {column["name"]: column for column in inspector.get_columns(table)}
        for name, length in columns.items():
            column = actual[name]
            if getattr(column["type"], "length", None) is None:
                op.alter_column(
                    table,
                    name,
                    existing_type=column["type"],
                    type_=sa.String(length),
                    existing_nullable=column["nullable"],
                    postgresql_using=f'"{name}"::varchar({length})',
                )


def upgrade() -> None:
    _make_text()
    for (table, old), new in CONSTRAINT_RENAMES.items():
        _rename_constraint(table, old, new)
    for (_, old), new in INDEX_RENAMES.items():
        _rename_index(old, new)


def downgrade() -> None:
    for (_, old), new in reversed(list(INDEX_RENAMES.items())):
        _rename_index(new, old)
    for (table, old), new in reversed(list(CONSTRAINT_RENAMES.items())):
        _rename_constraint(table, new, old)
    _make_varchar()
