from datetime import datetime, time

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Identity, Index, Integer,
    SmallInteger, Text, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class StaffMember(Base):
    __tablename__ = "staff_members"
    __table_args__ = (
        CheckConstraint("kind IN ('nurse','doctor','technician')", name="kind"),
        CheckConstraint("years_experience IS NULL OR years_experience BETWEEN 0 AND 60", name="experience"),
        CheckConstraint("bio_ar IS NULL OR char_length(bio_ar) <= 1500", name="bio_length"),
        CheckConstraint("NOT is_public OR (is_verified AND consent_recorded_at IS NOT NULL)", name="publication"),
    )
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    specialty: Mapped[str | None] = mapped_column(Text)
    years_experience: Mapped[int | None] = mapped_column(SmallInteger)
    bio_ar: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(Text)
    private_phone: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    consent_recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    credentials = relationship("StaffCredential", cascade="all, delete-orphan", order_by="StaffCredential.sort_order")
    services = relationship("CareService", secondary="staff_services")
    areas = relationship("Area", secondary="staff_areas")
    availability = relationship("StaffAvailability", cascade="all, delete-orphan")
    time_off = relationship("StaffTimeOff", cascade="all, delete-orphan")


class StaffCredential(Base):
    __tablename__ = "staff_credentials"
    __table_args__ = (
        CheckConstraint("year IS NULL OR year BETWEEN 1950 AND 2100", name="year"),
        Index("ix_staff_credentials_staff_id", "staff_id"),
    )
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    institution: Mapped[str | None] = mapped_column(Text)
    year: Mapped[int | None] = mapped_column(SmallInteger)
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))


class StaffService(Base):
    __tablename__ = "staff_services"
    __table_args__ = (Index("ix_staff_services_service_id", "service_id"),)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff_members.id", ondelete="CASCADE"), primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="CASCADE"), primary_key=True)


class StaffArea(Base):
    __tablename__ = "staff_areas"
    __table_args__ = (Index("ix_staff_areas_area_id", "area_id"),)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff_members.id", ondelete="CASCADE"), primary_key=True)
    area_id: Mapped[int] = mapped_column(ForeignKey("areas.id", ondelete="CASCADE"), primary_key=True)


class StaffAvailability(Base):
    __tablename__ = "staff_availability"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 1 AND 7", name="weekday"),
        CheckConstraint("end_time > start_time", name="time_order"),
        Index("ix_staff_availability_staff_id", "staff_id"),
    )
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False)
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(nullable=False)
    end_time: Mapped[time] = mapped_column(nullable=False)


class StaffTimeOff(Base):
    __tablename__ = "staff_time_off"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="time_order"),
        Index("ix_staff_time_off_staff_id", "staff_id"),
    )
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    staff_id: Mapped[int] = mapped_column(ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
