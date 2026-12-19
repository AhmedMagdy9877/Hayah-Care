from datetime import datetime, time
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.service_requests.schemas import normalize_phone

Kind = Literal["nurse", "doctor", "technician"]


class StaffCreate(BaseModel):
    kind: Kind
    full_name: str = Field(min_length=2, max_length=150)
    display_name: str = Field(min_length=2, max_length=150)
    specialty: str | None = Field(default=None, max_length=150)
    years_experience: int | None = Field(default=None, ge=0, le=60)
    bio_ar: str | None = Field(default=None, max_length=1500)
    photo_url: str | None = Field(default=None, max_length=500)
    private_phone: str | None = None
    is_active: bool = True
    is_verified: bool = False
    is_public: bool = False
    consent_confirmed: bool = False

    @field_validator("private_phone")
    @classmethod
    def phone(cls, value):
        return normalize_phone(value) if value else None

    @field_validator("photo_url")
    @classmethod
    def photo(cls, value):
        if value:
            parsed = urlsplit(value)
            if not (parsed.scheme == "https" and parsed.netloc) and (parsed.scheme or parsed.netloc):
                raise ValueError("أدخل رابط HTTPS أو مسارًا نسبيًا.")
        return value


class StaffUpdate(BaseModel):
    kind: Kind | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    display_name: str | None = Field(default=None, min_length=2, max_length=150)
    specialty: str | None = Field(default=None, max_length=150)
    years_experience: int | None = Field(default=None, ge=0, le=60)
    bio_ar: str | None = Field(default=None, max_length=1500)
    photo_url: str | None = Field(default=None, max_length=500)
    private_phone: str | None = None
    is_active: bool | None = None
    is_verified: bool | None = None
    is_public: bool | None = None
    consent_confirmed: bool | None = None

    _phone = field_validator("private_phone")(StaffCreate.phone.__func__)
    _photo = field_validator("photo_url")(StaffCreate.photo.__func__)


class Credential(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    institution: str | None = Field(default=None, max_length=200)
    year: int | None = Field(default=None, ge=1950, le=2100)
    sort_order: int = Field(default=0, ge=0, le=32000)
    model_config = ConfigDict(from_attributes=True)


class PublicCredential(BaseModel):
    title: str
    institution: str | None
    year: int | None
    model_config = ConfigDict(from_attributes=True)


class Slot(BaseModel):
    weekday: int = Field(ge=1, le=7)
    start_time: time
    end_time: time
    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def ordered(self):
        if self.end_time <= self.start_time or self.start_time.tzinfo or self.end_time.tzinfo:
            raise ValueError("يجب أن تكون نهاية الفترة بعد بدايتها بالتوقيت المحلي.")
        return self


class TimeOffCreate(BaseModel):
    starts_at: datetime
    ends_at: datetime
    reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def ordered(self):
        if not self.starts_at.tzinfo or not self.ends_at.tzinfo or self.ends_at <= self.starts_at:
            raise ValueError("أدخل وقتين متتابعين مع المنطقة الزمنية.")
        return self


class TimeOffResponse(TimeOffCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class StaffListItem(BaseModel):
    id: int
    kind: Kind
    display_name: str
    specialty: str | None
    years_experience: int | None
    photo_url: str | None
    short_bio: str | None
    available_now: bool


class NamedItem(BaseModel):
    id: int
    title_ar: str


class NamedArea(BaseModel):
    id: int
    name_ar: str


class StaffPublicDetail(StaffListItem):
    bio_ar: str | None
    credentials: list[PublicCredential]
    services: list[NamedItem]
    areas: list[NamedArea]


class StaffAdminDetail(StaffCreate):
    id: int
    consent_recorded_at: datetime | None
    credentials: list[Credential]
    service_ids: list[int]
    area_ids: list[int]
    availability: list[Slot]
    time_off: list[TimeOffResponse]


class StaffAdminListItem(BaseModel):
    id: int
    kind: Kind
    display_name: str
    specialty: str | None
    is_active: bool
    is_verified: bool
    is_public: bool
    model_config = ConfigDict(from_attributes=True)
