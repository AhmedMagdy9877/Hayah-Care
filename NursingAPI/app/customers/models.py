from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Identity, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import TYPE_CHECKING
from app.core.database import Base
if TYPE_CHECKING:
    from app.service_requests.models import ServiceRequest

class Customer(Base):
    __tablename__ = "customers"

    __table_args__ = (
        UniqueConstraint("phone", name="customers_phone_key"),
        CheckConstraint(
            "phone ~ '^01[0125][0-9]{8}$'",
            name="phone_format"
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )

    phone: Mapped[str] = mapped_column(Text, nullable=False)

    full_name: Mapped[str] = mapped_column(Text, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    # One customer -> many requests
    requests: Mapped[list["ServiceRequest"]] = relationship(
        back_populates="customer"
    )
