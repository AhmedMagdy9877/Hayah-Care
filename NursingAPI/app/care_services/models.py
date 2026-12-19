import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import pg_enum

if TYPE_CHECKING:
    from app.service_requests.models import ServiceRequest


class PriceUnit(str, enum.Enum):
    visit = "visit"   # جنيه (للزيارة)
    shift = "shift"   # لكل وردية
    day = "day"       # لليوم


class CareService(Base):
    __tablename__ = "services"

    __table_args__ = (
        CheckConstraint(
            "slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'",
            name="slug_format"
        ),
        UniqueConstraint("slug", name="services_slug_key"),
        Index("idx_services_active_order", "is_active", "sort_order"),
        Index("ix_services_category_id", "category_id"),
        CheckConstraint("default_duration_minutes IS NULL OR default_duration_minutes BETWEEN 5 AND 720", name="duration_range"),
    )

    id: Mapped[int] = mapped_column(
        Integer, Identity(always=True), primary_key=True
    )

    slug: Mapped[str] = mapped_column(Text, nullable=False)

    title_ar: Mapped[str] = mapped_column(Text, nullable=False)

    description_ar: Mapped[str | None] = mapped_column(Text)

    icon: Mapped[str | None] = mapped_column(Text)

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    sort_order: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    category_id: Mapped[int | None] = mapped_column(ForeignKey("service_categories.id", ondelete="SET NULL"))
    default_duration_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    category: Mapped["ServiceCategory | None"] = relationship(lazy="joined")

    @property
    def category_slug(self):
        return self.category.slug if self.category else None

    # One-to-One
    price: Mapped["ServicePrice | None"] = relationship(
        back_populates="service",
        uselist=False,
        cascade="all, delete-orphan"
    )

    # One-to-Many
    requests: Mapped[list["ServiceRequest"]] = relationship(
        back_populates="service"
    )


class ServicePrice(Base):
    """1:1 with services (PK == FK). amount NULL means 'price not set yet'."""

    __tablename__ = "service_prices"

    __table_args__ = (
        CheckConstraint(
            "amount IS NULL OR amount >= 0",
            name="amount_non_negative"
        ),
    )

    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id", ondelete="CASCADE"),
        primary_key=True
    )

    amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))

    currency: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, default="EGP", server_default="EGP"
    )

    unit: Mapped[PriceUnit] = mapped_column(
        pg_enum(PriceUnit, "price_unit"),
        nullable=False,
        default=PriceUnit.visit,
        server_default=PriceUnit.visit.value
    )

    includes_transport: Mapped[bool | None] = mapped_column(Boolean)

    includes_supplies: Mapped[bool | None] = mapped_column(Boolean)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    service: Mapped["CareService"] = relationship(back_populates="price")
