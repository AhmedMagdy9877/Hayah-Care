from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class AreaCreate(BaseModel):
    name_ar: str = Field(min_length=2, max_length=100)
    governorate: str = Field(default="الفيوم", max_length=100)
    transport_fee: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_active: bool = True


class AreaUpdate(BaseModel):
    name_ar: str | None = Field(default=None, min_length=2, max_length=100)
    governorate: str | None = Field(default=None, max_length=100)
    transport_fee: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    is_active: bool | None = None


class AreaResponse(BaseModel):
    id: int
    name_ar: str
    governorate: str
    transport_fee: Decimal | None

    model_config = ConfigDict(from_attributes=True)


class AdminAreaResponse(AreaResponse):
    is_active: bool
