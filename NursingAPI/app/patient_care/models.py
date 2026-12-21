from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Identity, Index, Integer, Text, UniqueConstraint, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CareAccount(Base):
    __tablename__ = "care_accounts"
    __table_args__ = (
        Index("uq_care_accounts_email", text("lower(email)"), unique=True),
        Index("uq_care_accounts_username", text("lower(username)"), unique=True, postgresql_where=text("username IS NOT NULL")),
        CheckConstraint("username IS NULL OR username ~ '^[A-Za-z0-9._-]{3,50}$'", name="username_format"),
        CheckConstraint("role IN ('patient','family','nurse','doctor','therapist')", name="role"),
    )
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    email: Mapped[str] = mapped_column(Text)
    username: Mapped[str | None] = mapped_column(Text)
    full_name: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    token_version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Patient(Base):
    __tablename__ = "care_patients"
    __table_args__ = (CheckConstraint("age BETWEEN 0 AND 130", name="age"),)
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    full_name: Mapped[str] = mapped_column(Text)
    identification: Mapped[str | None] = mapped_column(Text)
    age: Mapped[int] = mapped_column(Integer)
    medical_history: Mapped[str] = mapped_column(Text, server_default=text("''"))
    current_condition: Mapped[str] = mapped_column(Text, server_default=text("''"))
    diagnosis: Mapped[str | None] = mapped_column(Text)
    diagnosis_approved_by: Mapped[str | None] = mapped_column(Text)
    diagnosis_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    internal_notes: Mapped[str | None] = mapped_column(Text)
    monitoring_plan: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PatientAccess(Base):
    __tablename__ = "care_patient_access"
    __table_args__ = (
        Index("uq_care_designated_family", "patient_id", unique=True, postgresql_where=text("is_family AND is_active")),
    )
    patient_id: Mapped[int] = mapped_column(ForeignKey("care_patients.id", ondelete="RESTRICT"), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("care_accounts.id", ondelete="RESTRICT"), primary_key=True)
    permissions: Mapped[list] = mapped_column(JSONB)
    is_family: Mapped[bool] = mapped_column(Boolean)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    consent_reference: Mapped[str | None] = mapped_column(Text)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CareAudit(Base):
    __tablename__ = "care_audit"
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("care_patients.id", ondelete="RESTRICT"), index=True)
    actor: Mapped[str] = mapped_column(Text)
    actor_name: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    resource: Mapped[str] = mapped_column(Text)
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CareEntry(Base):
    __tablename__ = "care_entries"
    __table_args__ = (
        CheckConstraint("kind IN ('daily','handover','vital','fluid','medication','physiotherapy')", name="kind"),
        Index("ix_care_entries_patient_time", "patient_id", "observed_at"),
        UniqueConstraint("supersedes_id"),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    patient_id: Mapped[int] = mapped_column(ForeignKey("care_patients.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(Text)
    data: Mapped[dict] = mapped_column(JSONB)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    author: Mapped[str] = mapped_column(Text)
    author_name: Mapped[str] = mapped_column(Text)
    family_visible: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    supersedes_id: Mapped[UUID | None] = mapped_column(ForeignKey("care_entries.id", ondelete="RESTRICT"))
    correction_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CareTreatment(Base):
    __tablename__ = "care_treatments"
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("care_patients.id", ondelete="RESTRICT"), index=True)
    data: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CareShift(Base):
    __tablename__ = "care_shifts"
    __table_args__ = (CheckConstraint("ends_at = starts_at + interval '12 hours'", name="duration"),)
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("care_patients.id", ondelete="RESTRICT"), index=True)
    nurse_id: Mapped[int] = mapped_column(ForeignKey("care_accounts.id", ondelete="RESTRICT"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    departed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))


class CareAppointment(Base):
    __tablename__ = "care_appointments"
    __table_args__ = (
        CheckConstraint("kind IN ('doctor','vac','feeding_tube','allergy','physiotherapy','radiology','laboratory','home_visit')", name="kind"),
        CheckConstraint("status IN ('new','under_review','confirmed','completed','results_uploaded','cancelled')", name="status"),
    )
    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("care_patients.id", ondelete="RESTRICT"), index=True)
    kind: Mapped[str] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, server_default=text("'new'"))
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("care_accounts.id", ondelete="RESTRICT"))
    facility: Mapped[str | None] = mapped_column(Text)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CareDocument(Base):
    __tablename__ = "care_documents"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    patient_id: Mapped[int] = mapped_column(ForeignKey("care_patients.id", ondelete="RESTRICT"), index=True)
    appointment_id: Mapped[int | None] = mapped_column(ForeignKey("care_appointments.id", ondelete="RESTRICT"))
    filename: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(Text)
    byte_size: Mapped[int] = mapped_column(Integer)
    family_visible: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    consent_reference: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CareNotification(Base):
    __tablename__ = "care_notifications"
    __table_args__ = (UniqueConstraint("event_key", "recipient"),)
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    patient_id: Mapped[int] = mapped_column(ForeignKey("care_patients.id", ondelete="RESTRICT"), index=True)
    recipient: Mapped[str] = mapped_column(Text, index=True)
    event_key: Mapped[str] = mapped_column(Text)
    event: Mapped[str] = mapped_column(Text)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sms_status: Mapped[str] = mapped_column(Text, server_default=text("'pending'"))
    whatsapp_status: Mapped[str] = mapped_column(Text, server_default=text("'pending'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
