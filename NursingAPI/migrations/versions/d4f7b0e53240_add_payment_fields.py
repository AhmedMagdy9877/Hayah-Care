"""Add cash/online payment method, status, and reference to service_requests."""
from alembic import op
import sqlalchemy as sa

revision = "d4f7b0e53240"
down_revision = "c3e6a9d42130"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "service_requests",
        sa.Column("payment_method", sa.Text(), nullable=False, server_default=sa.text("'cash'")),
    )
    op.add_column(
        "service_requests",
        sa.Column("payment_status", sa.Text(), nullable=False, server_default=sa.text("'unpaid'")),
    )
    op.add_column(
        "service_requests",
        sa.Column("payment_reference", sa.Text(), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_service_requests_payment_method"),
        "service_requests",
        "payment_method IN ('cash', 'online')",
    )
    op.create_check_constraint(
        op.f("ck_service_requests_payment_status"),
        "service_requests",
        "payment_status IN ('unpaid', 'pending_verification', 'paid', 'refunded')",
    )
    op.create_check_constraint(
        op.f("ck_service_requests_payment_reference_length"),
        "service_requests",
        "payment_reference IS NULL OR char_length(payment_reference) <= 120",
    )


def downgrade():
    op.drop_constraint(op.f("ck_service_requests_payment_reference_length"), "service_requests", type_="check")
    op.drop_constraint(op.f("ck_service_requests_payment_status"), "service_requests", type_="check")
    op.drop_constraint(op.f("ck_service_requests_payment_method"), "service_requests", type_="check")
    op.drop_column("service_requests", "payment_reference")
    op.drop_column("service_requests", "payment_status")
    op.drop_column("service_requests", "payment_method")
