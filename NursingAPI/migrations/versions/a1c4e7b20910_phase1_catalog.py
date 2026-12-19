"""Add service categories, area prices and request addresses."""
from alembic import op
import sqlalchemy as sa

revision = "a1c4e7b20910"
down_revision = "8f2d1c7a9b40"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "service_categories",
        sa.Column("id", sa.SmallInteger(), sa.Identity(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("title_ar", sa.Text(), nullable=False),
        sa.Column("description_ar", sa.Text()),
        sa.Column("icon", sa.Text()),
        sa.Column("sort_order", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_categories")),
        sa.UniqueConstraint("slug", name=op.f("uq_service_categories_slug")),
        sa.CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name=op.f("ck_service_categories_slug_format")),
    )
    op.add_column("services", sa.Column("category_id", sa.SmallInteger(), nullable=True))
    op.add_column("services", sa.Column("default_duration_minutes", sa.SmallInteger(), nullable=True))
    op.create_foreign_key(op.f("fk_services_category_id_service_categories"), "services", "service_categories",
                          ["category_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_services_category_id", "services", ["category_id"])
    op.create_check_constraint(op.f("ck_services_duration_range"), "services",
                               "default_duration_minutes IS NULL OR default_duration_minutes BETWEEN 5 AND 720")
    op.create_table(
        "service_area_prices",
        sa.Column("service_id", sa.Integer(), nullable=False),
        sa.Column("area_id", sa.SmallInteger(), nullable=False),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("service_id", "area_id", name=op.f("pk_service_area_prices")),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE",
                                name=op.f("fk_service_area_prices_service_id_services")),
        sa.ForeignKeyConstraint(["area_id"], ["areas.id"], ondelete="CASCADE",
                                name=op.f("fk_service_area_prices_area_id_areas")),
        sa.CheckConstraint("amount >= 0", name=op.f("ck_service_area_prices_amount_non_negative")),
    )
    op.create_index("ix_service_area_prices_area_id", "service_area_prices", ["area_id"])
    op.add_column("service_requests", sa.Column("address_details", sa.Text(), nullable=True))
    op.add_column("service_requests", sa.Column("location_url", sa.Text(), nullable=True))
    op.create_check_constraint(op.f("ck_service_requests_address_length"), "service_requests",
                               "address_details IS NULL OR char_length(address_details) <= 300")
    op.create_check_constraint(op.f("ck_service_requests_location_url_format"), "service_requests",
                               "location_url IS NULL OR (char_length(location_url) <= 500 AND location_url LIKE 'https://%')")


def downgrade():
    op.drop_constraint(op.f("ck_service_requests_location_url_format"), "service_requests", type_="check")
    op.drop_constraint(op.f("ck_service_requests_address_length"), "service_requests", type_="check")
    op.drop_column("service_requests", "location_url")
    op.drop_column("service_requests", "address_details")
    op.drop_index("ix_service_area_prices_area_id", table_name="service_area_prices")
    op.drop_table("service_area_prices")
    op.drop_constraint(op.f("ck_services_duration_range"), "services", type_="check")
    op.drop_index("ix_services_category_id", table_name="services")
    op.drop_constraint(op.f("fk_services_category_id_service_categories"), "services", type_="foreignkey")
    op.drop_column("services", "default_duration_minutes")
    op.drop_column("services", "category_id")
    op.drop_table("service_categories")
