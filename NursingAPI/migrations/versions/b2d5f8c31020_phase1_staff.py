"""Add staff profiles, availability and preferred staff."""
from alembic import op
import sqlalchemy as sa

revision = "b2d5f8c31020"
down_revision = "a1c4e7b20910"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "staff_members",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("specialty", sa.Text()),
        sa.Column("years_experience", sa.SmallInteger()),
        sa.Column("bio_ar", sa.Text()),
        sa.Column("photo_url", sa.Text()),
        sa.Column("private_phone", sa.Text()),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_public", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("consent_recorded_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_members")),
        sa.CheckConstraint("kind IN ('nurse','doctor','technician')", name=op.f("ck_staff_members_kind")),
        sa.CheckConstraint("years_experience IS NULL OR years_experience BETWEEN 0 AND 60", name=op.f("ck_staff_members_experience")),
        sa.CheckConstraint("bio_ar IS NULL OR char_length(bio_ar) <= 1500", name=op.f("ck_staff_members_bio_length")),
        sa.CheckConstraint("NOT is_public OR (is_verified AND consent_recorded_at IS NOT NULL)", name=op.f("ck_staff_members_publication")),
    )
    op.create_table(
        "staff_credentials",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("staff_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("institution", sa.Text()),
        sa.Column("year", sa.SmallInteger()),
        sa.Column("sort_order", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_credentials")),
        sa.ForeignKeyConstraint(["staff_id"], ["staff_members.id"], ondelete="CASCADE", name=op.f("fk_staff_credentials_staff_id_staff_members")),
        sa.CheckConstraint("year IS NULL OR year BETWEEN 1950 AND 2100", name=op.f("ck_staff_credentials_year")),
    )
    op.create_index("ix_staff_credentials_staff_id", "staff_credentials", ["staff_id"])
    op.create_table(
        "staff_services",
        sa.Column("staff_id", sa.Integer(), nullable=False), sa.Column("service_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("staff_id", "service_id", name=op.f("pk_staff_services")),
        sa.ForeignKeyConstraint(["staff_id"], ["staff_members.id"], ondelete="CASCADE", name=op.f("fk_staff_services_staff_id_staff_members")),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE", name=op.f("fk_staff_services_service_id_services")),
    )
    op.create_index("ix_staff_services_service_id", "staff_services", ["service_id"])
    op.create_table(
        "staff_areas",
        sa.Column("staff_id", sa.Integer(), nullable=False), sa.Column("area_id", sa.SmallInteger(), nullable=False),
        sa.PrimaryKeyConstraint("staff_id", "area_id", name=op.f("pk_staff_areas")),
        sa.ForeignKeyConstraint(["staff_id"], ["staff_members.id"], ondelete="CASCADE", name=op.f("fk_staff_areas_staff_id_staff_members")),
        sa.ForeignKeyConstraint(["area_id"], ["areas.id"], ondelete="CASCADE", name=op.f("fk_staff_areas_area_id_areas")),
    )
    op.create_index("ix_staff_areas_area_id", "staff_areas", ["area_id"])
    op.create_table(
        "staff_availability",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("staff_id", sa.Integer(), nullable=False), sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False), sa.Column("end_time", sa.Time(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_availability")),
        sa.ForeignKeyConstraint(["staff_id"], ["staff_members.id"], ondelete="CASCADE", name=op.f("fk_staff_availability_staff_id_staff_members")),
        sa.CheckConstraint("weekday BETWEEN 1 AND 7", name=op.f("ck_staff_availability_weekday")),
        sa.CheckConstraint("end_time > start_time", name=op.f("ck_staff_availability_time_order")),
    )
    op.create_index("ix_staff_availability_staff_id", "staff_availability", ["staff_id"])
    op.create_table(
        "staff_time_off",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("staff_id", sa.Integer(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False), sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_staff_time_off")),
        sa.ForeignKeyConstraint(["staff_id"], ["staff_members.id"], ondelete="CASCADE", name=op.f("fk_staff_time_off_staff_id_staff_members")),
        sa.CheckConstraint("ends_at > starts_at", name=op.f("ck_staff_time_off_time_order")),
    )
    op.create_index("ix_staff_time_off_staff_id", "staff_time_off", ["staff_id"])
    op.add_column("service_requests", sa.Column("preferred_staff_id", sa.Integer(), nullable=True))
    op.create_foreign_key(op.f("fk_service_requests_preferred_staff_id_staff_members"), "service_requests", "staff_members",
                          ["preferred_staff_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_service_requests_preferred_staff_id", "service_requests", ["preferred_staff_id"])


def downgrade():
    op.drop_index("ix_service_requests_preferred_staff_id", table_name="service_requests")
    op.drop_constraint(op.f("fk_service_requests_preferred_staff_id_staff_members"), "service_requests", type_="foreignkey")
    op.drop_column("service_requests", "preferred_staff_id")
    for table in ("staff_time_off", "staff_availability", "staff_areas", "staff_services", "staff_credentials", "staff_members"):
        op.drop_table(table)
