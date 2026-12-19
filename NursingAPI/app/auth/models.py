import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Identity, Index, Integer, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.types import pg_enum


class AdminRole(str, enum.Enum):
    owner = "owner"
    admin = "admin"
    staff = "staff"


class AdminUser(Base):
    __tablename__ = "admin_users"

    __table_args__ = (
        # case-insensitive unique email
        Index("uq_admin_users_email", text("lower(email)"), unique=True),
    )

    id: Mapped[int] = mapped_column(
        Integer, Identity(always=True), primary_key=True
    )

    email: Mapped[str] = mapped_column(Text, nullable=False)

    password_hash: Mapped[str] = mapped_column(Text, nullable=False)

    full_name: Mapped[str] = mapped_column(Text, nullable=False)

    role: Mapped[AdminRole] = mapped_column(
        pg_enum(AdminRole, "admin_role"),
        nullable=False,
        default=AdminRole.staff,
        server_default=AdminRole.staff.value
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
