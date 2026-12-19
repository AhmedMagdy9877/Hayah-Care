import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

HEX_PATTERN = r"^#[0-9A-Fa-f]{6}$"


def normalize_whatsapp(value: str | None) -> str | None:
    """Store international digits only (what wa.me expects): 2010XXXXXXXX"""
    if value is None:
        return None

    digits = re.sub(r"[\s\-+()]", "", value)

    if re.fullmatch(r"01[0125][0-9]{8}", digits):  # local Egyptian format
        digits = "20" + digits[1:]

    if not re.fullmatch(r"[0-9]{10,15}", digits):
        raise ValueError("رقم واتساب غير صحيح (استخدم الصيغة الدولية)")

    return digits


class TrustItemResponse(BaseModel):
    icon: str | None
    title: str
    subtitle: str | None
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class StepResponse(BaseModel):
    step_number: int
    title: str
    description: str | None

    model_config = ConfigDict(from_attributes=True)


class SiteSettingsResponse(BaseModel):
    brand_name_ar: str
    brand_name_en: str
    logo_url: str | None
    tagline_ar: str | None

    primary_color: str
    secondary_color: str
    background_color: str

    whatsapp_number: str | None
    phone: str | None
    working_hours: str | None

    hero_eyebrow: str | None
    hero_title: str | None
    hero_subtitle: str | None

    service_city: str
    emergency_notice: str | None
    footer_text: str | None

    trust_items: list[TrustItemResponse]
    steps: list[StepResponse]

    model_config = ConfigDict(from_attributes=True)


class AdminSiteSettingsResponse(SiteSettingsResponse):
    updated_at: datetime


class SiteSettingsUpdate(BaseModel):
    brand_name_ar: str | None = Field(default=None, min_length=1, max_length=100)
    brand_name_en: str | None = Field(default=None, min_length=1, max_length=100)
    logo_url: str | None = None
    tagline_ar: str | None = Field(default=None, max_length=200)

    primary_color: str | None = Field(default=None, pattern=HEX_PATTERN)
    secondary_color: str | None = Field(default=None, pattern=HEX_PATTERN)
    background_color: str | None = Field(default=None, pattern=HEX_PATTERN)

    whatsapp_number: str | None = None
    phone: str | None = Field(default=None, max_length=30)
    working_hours: str | None = Field(default=None, max_length=200)

    hero_eyebrow: str | None = Field(default=None, max_length=200)
    hero_title: str | None = Field(default=None, max_length=300)
    hero_subtitle: str | None = None

    service_city: str | None = Field(default=None, min_length=1, max_length=100)
    emergency_notice: str | None = None
    footer_text: str | None = Field(default=None, max_length=300)

    _normalize_whatsapp = field_validator("whatsapp_number")(normalize_whatsapp)


class TrustItemInput(BaseModel):
    icon: str | None = Field(default=None, max_length=50)
    title: str = Field(min_length=1, max_length=150)
    subtitle: str | None = Field(default=None, max_length=300)


class StepInput(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str | None = None


class TrustItemsReplace(BaseModel):
    # order in the list == display order
    items: list[TrustItemInput] = Field(max_length=12)


class StepsReplace(BaseModel):
    # order in the list == step number (1, 2, 3 ...)
    steps: list[StepInput] = Field(max_length=10)
