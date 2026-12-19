import re
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.care_services.models import PriceUnit
from app.service_requests.models import (
    RequestSource,
    RequestStatus,
    TimeSlot,
)

# Arabic-Indic (٠-٩) and Persian (۰-۹) digits -> ASCII
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize_phone(raw: str) -> str:
    """
    Accepts: 01012345678 | +201012345678 | 00201012345678 | 201012345678
             | '0101 234 5678' | '٠١٠١٢٣٤٥٦٧٨'
    Returns the canonical local form: 01012345678
    """
    phone = raw.translate(_DIGITS)
    phone = re.sub(r"[\s\-().]", "", phone)

    if phone.startswith("+20"):
        phone = "0" + phone[3:]
    elif phone.startswith("0020"):
        phone = "0" + phone[4:]
    elif phone.startswith("20") and len(phone) == 12:
        phone = "0" + phone[2:]

    if not re.fullmatch(r"01[0125][0-9]{8}", phone):
        raise ValueError("رقم الموبايل غير صحيح")

    return phone


# ------------------------------------------------------------------
# Public: create request (the website form)
# ------------------------------------------------------------------
class ServiceRequestCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=100)
    phone: str
    service_id: int = Field(gt=0)
    preferred_staff_id: int | None = Field(default=None, gt=0, le=2147483647)
    area_id: int | None = Field(default=None, gt=0)
    area_text: str = Field(min_length=2, max_length=100)
    address_details: str | None = Field(default=None, max_length=300)
    location_url: str | None = Field(default=None, max_length=500, pattern=r"^https://[^\s]+$")
    preferred_date: date | None = None
    preferred_time: TimeSlot | None = None
    payment_method: Literal["cash", "online"] = "cash"
    payment_reference: str | None = Field(default=None, max_length=120)
    details: str | None = Field(default=None, max_length=500)
    consent: bool

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return normalize_phone(value)

    @field_validator("consent")
    @classmethod
    def _consent(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("الموافقة على استخدام البيانات مطلوبة")
        return value

    @field_validator("preferred_date")
    @classmethod
    def _date_not_past(cls, value: date | None) -> date | None:
        # compare with the UTC date: always >= Cairo "yesterday", so a user
        # picking "today" just after midnight Cairo time is never rejected
        if value is not None and value < datetime.now(timezone.utc).date():
            raise ValueError("اليوم المفضل لا يمكن أن يكون في الماضي")
        return value

    @field_validator("details", "payment_reference")
    @classmethod
    def _empty_details(cls, value: str | None) -> str | None:
        return value or None


class ServiceRequestCreatedResponse(BaseModel):
    public_id: uuid.UUID
    status: RequestStatus
    service_title_snapshot: str
    payment_method: Literal["cash", "online"] = "cash"
    payment_status: Literal["unpaid", "pending_verification", "paid", "refunded"] = "unpaid"
    created_at: datetime
    message: str = "تم استلام طلبك، وسنتواصل معك لتأكيد التفاصيل. هذا ليس حجزًا مؤكدًا."

    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------
# Admin
# ------------------------------------------------------------------
class CustomerSummary(BaseModel):
    id: int
    phone: str
    full_name: str

    model_config = ConfigDict(from_attributes=True)


class StatusHistoryResponse(BaseModel):
    id: int
    from_status: RequestStatus | None
    to_status: RequestStatus
    changed_by: int | None
    note: str | None
    changed_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ServiceRequestListItem(BaseModel):
    id: int
    public_id: uuid.UUID
    requester_name: str
    customer: CustomerSummary
    service_id: int
    service_title_snapshot: str
    area_text: str
    preferred_date: date | None
    preferred_time: TimeSlot | None
    status: RequestStatus
    payment_method: Literal["cash", "online"] = "cash"
    payment_status: Literal["unpaid", "pending_verification", "paid", "refunded"] = "unpaid"
    assigned_to: int | None
    scheduled_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PreferredStaff(BaseModel):
    id: int
    display_name: str
    model_config = ConfigDict(from_attributes=True)


class ServiceRequestDetail(ServiceRequestListItem):
    preferred_staff_id: int | None = None
    preferred_staff: PreferredStaff | None = None
    staff_id: int | None = None
    staff_member: PreferredStaff | None = None
    duration_minutes: int | None = None
    area_id: int | None
    address_details: str | None = None
    location_url: str | None = None
    details: str | None
    price_amount_snapshot: Decimal | None
    price_unit_snapshot: PriceUnit | None
    final_price: Decimal | None
    payment_reference: str | None = None
    internal_notes: str | None
    source: RequestSource
    consent_at: datetime
    consent_text_version: str | None
    updated_at: datetime
    history: list[StatusHistoryResponse]


class PaginatedRequests(BaseModel):
    items: list[ServiceRequestListItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class StatusUpdate(BaseModel):
    status: RequestStatus
    note: str | None = Field(default=None, max_length=500)


class AdminRequestUpdate(BaseModel):
    # exclude_unset in the route => null clears the field
    assigned_to: int | None = Field(default=None, gt=0)
    scheduled_at: datetime | None = None
    final_price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    payment_method: Literal["cash", "online"] | None = None
    payment_status: Literal["unpaid", "pending_verification", "paid", "refunded"] | None = None
    payment_reference: str | None = Field(default=None, max_length=120)
    internal_notes: str | None = None


class ServiceCount(BaseModel):
    service_id: int
    title_ar: str
    count: int


class RequestStats(BaseModel):
    total: int
    by_status: dict[RequestStatus, int]
    by_service: list[ServiceCount]
