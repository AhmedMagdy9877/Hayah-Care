from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.care_services.models import PriceUnit


class CategoryCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)
    title_ar: str = Field(min_length=2, max_length=150)
    description_ar: str | None = Field(default=None, max_length=1500)
    icon: str | None = Field(default=None, max_length=50)
    sort_order: int = Field(default=0, ge=0, le=32000)
    is_active: bool = True


class CategoryUpdate(BaseModel):
    title_ar: str | None = Field(default=None, min_length=2, max_length=150)
    description_ar: str | None = Field(default=None, max_length=1500)
    icon: str | None = Field(default=None, max_length=50)
    sort_order: int | None = Field(default=None, ge=0, le=32000)
    is_active: bool | None = None


class CategoryResponse(CategoryCreate):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CategoryService(BaseModel):
    id: int
    slug: str


class PublicCategory(BaseModel):
    id: int
    slug: str
    title_ar: str
    description_ar: str | None
    icon: str | None
    sort_order: int
    services: list[CategoryService]


class AreaPriceItem(BaseModel):
    area_id: int = Field(gt=0, le=32767)
    amount: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)


class AreaPriceList(BaseModel):
    items: list[AreaPriceItem]

    @model_validator(mode="after")
    def unique_areas(self):
        ids = [item.area_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("المنطقة مكررة")
        return self


class AreaPriceResponse(BaseModel):
    area_id: int
    amount: Decimal
    model_config = ConfigDict(from_attributes=True)


class QuoteResponse(BaseModel):
    service_id: int
    area_id: int
    price_status: str
    base_amount: Decimal | None
    transport_fee: Decimal | None
    transport_included: bool | None
    total: Decimal | None
    currency: str
    unit: PriceUnit
    includes_supplies: bool | None
    note_ar: str | None
