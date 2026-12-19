from typing import TYPE_CHECKING
import enum
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.care_services.models import PriceUnit
from app.core.database import Base
from app.core.types import pg_enum


if TYPE_CHECKING:  # only for the editor / type checker; never runs
    from app.areas.models import Area
    from app.auth.models import AdminUser
    from app.care_services.models import CareService
    from app.customers.models import Customer

class TimeSlot(str, enum.Enum):
    morning = "morning"     # صباحًا
    noon = "noon"           # ظهرًا
    evening = "evening"     # مساءً
    flexible = "flexible"   # حسب التوفر


class RequestStatus(str, enum.Enum):
    new = "new"
    contacted = "contacted"
    confirmed = "confirmed"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"
    rejected = "rejected"


class RequestSource(str, enum.Enum):
    web_form = "web_form"
    whatsapp = "whatsapp"
    phone = "phone"


class ServiceRequest(Base):
    __tablename__ = "service_requests"

    __table_args__ = (
        CheckConstraint("consent_accepted = true", name="consent_required"),
        CheckConstraint("address_details IS NULL OR char_length(address_details) <= 300", name="address_length"),
        CheckConstraint("location_url IS NULL OR (char_length(location_url) <= 500 AND location_url LIKE 'https://%')", name="location_url_format"),
        CheckConstraint(
            "final_price IS NULL OR final_price >= 0",
            name="final_price_non_negative"
        ),
        CheckConstraint(
            "details IS NULL OR char_length(details) <= 500",
            name="details_max_length"
        ),
        CheckConstraint("payment_method IN ('cash', 'online')", name="payment_method"),
        CheckConstraint(
            "payment_status IN ('unpaid', 'pending_verification', 'paid', 'refunded')",
            name="payment_status"
        ),
        CheckConstraint(
            "payment_reference IS NULL OR char_length(payment_reference) <= 120",
            name="payment_reference_length"
        ),
        UniqueConstraint("public_id", name="service_requests_public_id_key"),
        Index("idx_requests_status_created", "status", text("created_at DESC")),
        Index("idx_requests_customer", "customer_id"),
        Index("ix_service_requests_preferred_staff_id", "preferred_staff_id"),
        CheckConstraint("duration_minutes IS NULL OR duration_minutes BETWEEN 5 AND 1440", name="duration_range"),
        Index("ix_service_requests_staff_schedule", "staff_id", "scheduled_at", postgresql_where=text("staff_id IS NOT NULL")),
        Index("idx_requests_service", "service_id"),
        Index(
            "idx_requests_assigned", "assigned_to",
            postgresql_where=text("assigned_to IS NOT NULL")
        ),
        Index(
            "idx_requests_scheduled", "scheduled_at",
            postgresql_where=text("scheduled_at IS NOT NULL")
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )

    # safe to expose in URLs (the integer id is guessable)
    public_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        nullable=False,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid()
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )

    requester_name: Mapped[str] = mapped_column(Text, nullable=False)

    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT"), nullable=False
    )

    # snapshot at request time: later price edits don't rewrite history
    service_title_snapshot: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    price_amount_snapshot: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2)
    )
    price_unit_snapshot: Mapped[PriceUnit | None] = mapped_column(
        pg_enum(PriceUnit, "price_unit")
    )

    area_id: Mapped[int | None] = mapped_column(
        ForeignKey("areas.id", ondelete="SET NULL")
    )
    area_text: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff_members.id", ondelete="SET NULL"))
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff_members.id", ondelete="SET NULL"))
    duration_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    address_details: Mapped[str | None] = mapped_column(Text)
    location_url: Mapped[str | None] = mapped_column(Text)

    preferred_date: Mapped[date | None] = mapped_column(Date)
    preferred_time: Mapped[TimeSlot | None] = mapped_column(
        pg_enum(TimeSlot, "time_slot")
    )
    details: Mapped[str | None] = mapped_column(Text)

    consent_accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    consent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    consent_text_version: Mapped[str | None] = mapped_column(Text)

    status: Mapped[RequestStatus] = mapped_column(
        pg_enum(RequestStatus, "request_status"),
        nullable=False,
        default=RequestStatus.new,
        server_default=RequestStatus.new.value
    )
    source: Mapped[RequestSource] = mapped_column(
        pg_enum(RequestSource, "request_source"),
        nullable=False,
        default=RequestSource.web_form,
        server_default=RequestSource.web_form.value
    )

    assigned_to: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL")
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    final_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    payment_method: Mapped[str] = mapped_column(
        Text, nullable=False, default="cash", server_default=text("'cash'")
    )
    payment_status: Mapped[str] = mapped_column(
        Text, nullable=False, default="unpaid", server_default=text("'unpaid'")
    )
    payment_reference: Mapped[str | None] = mapped_column(Text)
    internal_notes: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    customer: Mapped["Customer"] = relationship(back_populates="requests")
    service: Mapped["CareService"] = relationship(back_populates="requests")
    area: Mapped["Area | None"] = relationship(back_populates="requests")
    preferred_staff = relationship("StaffMember", foreign_keys=[preferred_staff_id])
    staff_member = relationship("StaffMember", foreign_keys=[staff_id])
    assignee: Mapped["AdminUser | None"] = relationship(
        foreign_keys=[assigned_to]
    )

    # One-to-Many
    history: Mapped[list["RequestStatusHistory"]] = relationship(
        back_populates="request",
        cascade="all, delete-orphan",
        order_by="RequestStatusHistory.id"
    )


class RequestStatusHistory(Base):
    __tablename__ = "request_status_history"

    __table_args__ = (
        Index("idx_status_history_request", "request_id", "changed_at"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )

    request_id: Mapped[int] = mapped_column(
        ForeignKey("service_requests.id", ondelete="CASCADE"), nullable=False
    )

    from_status: Mapped[RequestStatus | None] = mapped_column(
        pg_enum(RequestStatus, "request_status")
    )
    to_status: Mapped[RequestStatus] = mapped_column(
        pg_enum(RequestStatus, "request_status"), nullable=False
    )

    # NULL = created by the system / public form
    changed_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL")
    )

    note: Mapped[str | None] = mapped_column(Text)

    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    request: Mapped["ServiceRequest"] = relationship(back_populates="history")
