"""Add optional username login to care_accounts."""
from alembic import op
import sqlalchemy as sa

revision = "f6b9d2a75460"
down_revision = "e5a8c1f64350"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("care_accounts", sa.Column("username", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_care_accounts_username_format"),
        "care_accounts",
        "username IS NULL OR username ~ '^[A-Za-z0-9._-]{3,50}$'",
    )
    op.create_index(
        "uq_care_accounts_username",
        "care_accounts",
        [sa.text("lower(username)")],
        unique=True,
        postgresql_where=sa.text("username IS NOT NULL"),
    )


def downgrade():
    op.drop_index("uq_care_accounts_username", table_name="care_accounts")
    op.drop_constraint(op.f("ck_care_accounts_username_format"), "care_accounts", type_="check")
    op.drop_column("care_accounts", "username")
