from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.care_services.models import PriceUnit

SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class PriceUpdate(BaseModel):
    # PATCH semantics: only fields the client SENT are applied, so
    # {"amount": null} really means "unset the price" (back to "يُضاف السعر").
    amount: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    unit: PriceUnit | None = None
    includes_transport: bool | None = None
    includes_supplies: bool | None = None


class PriceResponse(BaseModel):
    amount: Decimal | None
    currency: str
    unit: PriceUnit
    includes_transport: bool | None
    includes_supplies: bool | None

    model_config = ConfigDict(from_attributes=True)


class ServiceCreate(BaseModel):
    slug: str = Field(pattern=SLUG_PATTERN, max_length=80)
    title_ar: str = Field(min_length=2, max_length=150)
    description_ar: str | None = None
    icon: str | None = Field(default=None, max_length=50)
    sort_order: int = Field(default=0, ge=0, le=32000)
    is_active: bool = True
    price: PriceUpdate | None = None
    category_id: int | None = Field(default=None, gt=0)
    default_duration_minutes: int | None = Field(default=None, ge=5, le=720)


class ServiceUpdate(BaseModel):
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=80)
    title_ar: str | None = Field(default=None, min_length=2, max_length=150)
    description_ar: str | None = None
    icon: str | None = Field(default=None, max_length=50)
    sort_order: int | None = Field(default=None, ge=0, le=32000)
    is_active: bool | None = None
    category_id: int | None = Field(default=None, gt=0)
    default_duration_minutes: int | None = Field(default=None, ge=5, le=720)


class ServiceResponse(BaseModel):
    """Public shape (what the website shows)."""
    id: int
    slug: str
    title_ar: str
    description_ar: str | None
    icon: str | None
    sort_order: int
    price: PriceResponse | None
    category_slug: str | None = None
    default_duration_minutes: int | None = None

    model_config = ConfigDict(from_attributes=True)


class AdminServiceResponse(ServiceResponse):
    category_id: int | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
