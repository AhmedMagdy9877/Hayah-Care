"""Add visit assignments, duration and schedule index."""
from alembic import op
import sqlalchemy as sa

revision = "c3e6a9d42130"
down_revision = "b2d5f8c31020"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("service_requests", sa.Column("staff_id", sa.Integer(), nullable=True))
    op.add_column("service_requests", sa.Column("duration_minutes", sa.SmallInteger(), nullable=True))
    op.create_foreign_key(op.f("fk_service_requests_staff_id_staff_members"), "service_requests", "staff_members",
                          ["staff_id"], ["id"], ondelete="SET NULL")
    op.create_check_constraint(op.f("ck_service_requests_duration_range"), "service_requests",
                               "duration_minutes IS NULL OR duration_minutes BETWEEN 5 AND 1440")
    op.create_index("ix_service_requests_staff_schedule", "service_requests", ["staff_id", "scheduled_at"],
                    postgresql_where=sa.text("staff_id IS NOT NULL"))


def downgrade():
    op.drop_index("ix_service_requests_staff_schedule", table_name="service_requests")
    op.drop_constraint(op.f("ck_service_requests_duration_range"), "service_requests", type_="check")
    op.drop_constraint(op.f("fk_service_requests_staff_id_staff_members"), "service_requests", type_="foreignkey")
    op.drop_column("service_requests", "duration_minutes")
    op.drop_column("service_requests", "staff_id")
