from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Identity,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Area(Base):
    __tablename__ = "areas"

    __table_args__ = (
        UniqueConstraint("name_ar", name="areas_name_ar_key"),
        CheckConstraint(
            "transport_fee IS NULL OR transport_fee >= 0",
            name="transport_fee_non_negative"
        ),
    )

    id: Mapped[int] = mapped_column(
        SmallInteger, Identity(always=True), primary_key=True
    )

    name_ar: Mapped[str] = mapped_column(Text, nullable=False)

    governorate: Mapped[str] = mapped_column(
        Text, nullable=False, default="الفيوم", server_default="الفيوم"
    )

    transport_fee: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )

    requests: Mapped[list["ServiceRequest"]] = relationship(
        back_populates="area"
    )
