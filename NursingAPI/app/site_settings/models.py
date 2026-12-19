from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

HEX = "'^#[0-9A-Fa-f]{6}$'"


class SiteSettings(Base):
    """Singleton: exactly one row (id = 1). Brand name/logo live HERE, not in code."""

    __tablename__ = "site_settings"

    __table_args__ = (
        CheckConstraint("id = 1", name="singleton"),
        CheckConstraint(f"primary_color ~ {HEX}", name="primary_color_hex"),
        CheckConstraint(f"secondary_color ~ {HEX}", name="secondary_color_hex"),
        CheckConstraint(f"background_color ~ {HEX}", name="background_color_hex"),
        CheckConstraint(
            "whatsapp_number IS NULL OR whatsapp_number ~ '^[0-9]{10,15}$'",
            name="whatsapp_format"
        ),
    )

    id: Mapped[int] = mapped_column(
        SmallInteger, primary_key=True, default=1, server_default=text("1")
    )

    # brand
    brand_name_ar: Mapped[str] = mapped_column(Text, nullable=False)
    brand_name_en: Mapped[str] = mapped_column(Text, nullable=False)
    logo_url: Mapped[str | None] = mapped_column(Text)
    tagline_ar: Mapped[str | None] = mapped_column(Text)

    # theme
    primary_color: Mapped[str] = mapped_column(
        Text, nullable=False, default="#087F8C", server_default="#087F8C"
    )
    secondary_color: Mapped[str] = mapped_column(
        Text, nullable=False, default="#123246", server_default="#123246"
    )
    background_color: Mapped[str] = mapped_column(
        Text, nullable=False, default="#F3F8F8", server_default="#F3F8F8"
    )

    # contact
    whatsapp_number: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    working_hours: Mapped[str | None] = mapped_column(Text)

    # hero
    hero_eyebrow: Mapped[str | None] = mapped_column(Text)
    hero_title: Mapped[str | None] = mapped_column(Text)
    hero_subtitle: Mapped[str | None] = mapped_column(Text)

    # misc
    service_city: Mapped[str] = mapped_column(
        Text, nullable=False, default="الفيوم", server_default="الفيوم"
    )
    emergency_notice: Mapped[str | None] = mapped_column(Text)
    footer_text: Mapped[str | None] = mapped_column(Text)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    # One-to-Many
    trust_items: Mapped[list["TrustItem"]] = relationship(
        back_populates="site",
        cascade="all, delete-orphan",
        order_by="TrustItem.sort_order"
    )

    steps: Mapped[list["ProcessStep"]] = relationship(
        back_populates="site",
        cascade="all, delete-orphan",
        order_by="ProcessStep.step_number"
    )


class TrustItem(Base):
    __tablename__ = "trust_items"

    id: Mapped[int] = mapped_column(
        SmallInteger, Identity(always=True), primary_key=True
    )

    site_id: Mapped[int] = mapped_column(
        ForeignKey("site_settings.id", ondelete="CASCADE"),
        nullable=False,
        default=1,
        server_default=text("1")
    )

    icon: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    subtitle: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )

    site: Mapped["SiteSettings"] = relationship(back_populates="trust_items")


class ProcessStep(Base):
    __tablename__ = "process_steps"

    __table_args__ = (
        UniqueConstraint("site_id", "step_number", name="process_steps_site_id_step_number_key"),
        CheckConstraint("step_number > 0", name="step_number_positive"),
    )

    id: Mapped[int] = mapped_column(
        SmallInteger, Identity(always=True), primary_key=True
    )

    site_id: Mapped[int] = mapped_column(
        ForeignKey("site_settings.id", ondelete="CASCADE"),
        nullable=False,
        default=1,
        server_default=text("1")
    )

    step_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    site: Mapped["SiteSettings"] = relationship(back_populates="steps")
