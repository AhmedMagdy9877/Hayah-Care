from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.service_requests.models import RequestStatus


class Assignment(BaseModel):
    staff_id: int | None = Field(gt=0, le=2147483647)
    scheduled_at: datetime | None
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    override: bool = False
    override_reason: str | None = Field(default=None, max_length=500)

    @field_validator("scheduled_at")
    @classmethod
    def aware(cls, value):
        if value is not None and value.tzinfo is None:
            raise ValueError("أرسل الموعد مع المنطقة الزمنية.")
        return value


class StaffSummary(BaseModel):
    id: int
    display_name: str


class Visit(BaseModel):
    request_id: int
    starts_at: datetime | None
    ends_at: datetime | None
    status: RequestStatus
    service_title: str
    area_text: str
    address_details: str | None
    customer_name: str
    customer_phone: str
    staff: StaffSummary | None


class ScheduleDay(BaseModel):
    date: date
    visits: list[Visit]


class ScheduleResponse(BaseModel):
    days: list[ScheduleDay]
    unassigned: list[Visit]
