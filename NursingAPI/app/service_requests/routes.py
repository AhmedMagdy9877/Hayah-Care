from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentAdmin, get_current_admin
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import enforce, ip_rate_limit
from app.service_requests import service
from app.service_requests.notifications import (
    send_manual_customer_sms,
    send_new_request_customer_sms,
    send_new_request_email,
    send_new_request_telegram,
    send_request_update_customer_sms,
    send_request_update_telegram,
)
from app.service_requests.models import RequestStatus
from app.service_requests.schemas import (
    AdminRequestUpdate,
    PaginatedRequests,
    RequestStats,
    ServiceRequestCreate,
    ServiceRequestCreatedResponse,
    ServiceRequestDetail,
    StatusUpdate,
)

# ------------------------------------------------------------------
# Public: the website form
# ------------------------------------------------------------------
router = APIRouter(
    prefix="/requests",
    tags=["Requests"]
)


@router.post(
    "/",
    response_model=ServiceRequestCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(ip_rate_limit(
            "requests",
            settings.REQUEST_RATE_LIMIT_PER_IP,
            settings.REQUEST_RATE_LIMIT_WINDOW_SECONDS
        ))
    ]
)
def create_request(
    data: ServiceRequestCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    # 2nd limiter: per phone number (data.phone is already normalised,
    # so '+20 10..' and '010..' share the same bucket)
    enforce(
        f"rl:requests:phone:{data.phone}",
        settings.REQUEST_RATE_LIMIT_PER_PHONE,
        settings.REQUEST_RATE_LIMIT_WINDOW_SECONDS
    )

    created = service.create_request(db, data.model_dump())
    background_tasks.add_task(
        send_new_request_email,
        created.service_title_snapshot,
        created.area_text,
        created.created_at
    )
    background_tasks.add_task(
        send_new_request_telegram,
        created.service_title_snapshot,
        created.area_text,
        created.created_at,
        created.id
    )
    background_tasks.add_task(
        send_new_request_customer_sms,
        data.phone,
        created.id,
        created.service_title_snapshot,
    )
    return created


# ------------------------------------------------------------------
# Admin (any active admin: owner / admin / staff)
# ------------------------------------------------------------------
admin_router = APIRouter(
    prefix="/requests",
    tags=["Admin · Requests"],
    dependencies=[Depends(get_current_admin)]
)


@admin_router.get("/", response_model=PaginatedRequests)
def admin_list_requests(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    # "status" would shadow fastapi.status, so the python name differs
    status_filter: RequestStatus | None = Query(default=None, alias="status"),
    service_id: int | None = Query(default=None, gt=0),
    assigned_to: int | None = Query(default=None, gt=0),
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = Query(default=None, max_length=100),
    sort_by: Literal["id", "created_at", "preferred_date", "scheduled_at", "status"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    db: Session = Depends(get_db)
):
    return service.get_all_requests(
        db,
        page,
        page_size,
        status_filter,
        service_id,
        assigned_to,
        date_from,
        date_to,
        search,
        sort_by,
        order
    )


# NOTE: declared BEFORE "/{request_id}" so "stats" isn't parsed as an id
@admin_router.get("/stats", response_model=RequestStats)
def admin_request_stats(db: Session = Depends(get_db)):
    return service.get_stats(db)


@admin_router.get("/{request_id}", response_model=ServiceRequestDetail)
def admin_get_request(request_id: int, db: Session = Depends(get_db)):
    return service.get_request(db, request_id)


@admin_router.patch("/{request_id}/status", response_model=ServiceRequestDetail)
def admin_change_status(
    request_id: int,
    data: StatusUpdate,
    admin: CurrentAdmin,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    updated = service.change_status(
        db,
        request_id,
        data.status,
        data.note,
        admin.id
    )
    background_tasks.add_task(
        send_request_update_telegram,
        updated.id,
        updated.service_title_snapshot,
        updated.area_text,
        updated.status.value,
        "تأكيد الطلب" if updated.status == RequestStatus.confirmed else "تحديث حالة الطلب",
        updated.scheduled_at,
        updated.staff_member.display_name if updated.staff_member else None,
    )
    background_tasks.add_task(
        send_request_update_customer_sms,
        updated.customer.phone,
        updated.id,
        updated.service_title_snapshot,
        updated.status.value,
        updated.scheduled_at,
        updated.staff_member.display_name if updated.staff_member else None,
        updated.final_price,
        "status",
    )
    return updated


class ManualSmsRequest(BaseModel):
    message: str = Field(min_length=5, max_length=700)


@admin_router.post("/{request_id}/send-sms")
def admin_send_sms(
    request_id: int,
    data: ManualSmsRequest,
    db: Session = Depends(get_db)
):
    req = service.get_request(db, request_id)
    ok, reason = send_manual_customer_sms(req.customer.phone, data.message)
    if ok:
        return {"sent": True, "provider": reason}
    if reason in ("NOT_CONFIGURED", "INCOMPLETE_CONFIG"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="بوابة SMS التلقائية غير مفعّلة بعد. أضف SMS_PROVIDER (twilio أو webhook) وبيانات الحساب في ملف .env، أو استخدم زر واتساب الآن."
        )
    if reason == "RATE_LIMITED":
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="تم تجاوز الحد المسموح لإرسال رسائل SMS حاليًا. حاول بعد قليل."
        )
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="تعذر إرسال رسالة SMS عبر المزوّد. تحقق من إعدادات بوابة SMS."
    )


@admin_router.patch("/{request_id}", response_model=ServiceRequestDetail)
def admin_update_request(
    request_id: int,
    data: AdminRequestUpdate,
    admin: CurrentAdmin,
    db: Session = Depends(get_db)
):
    return service.update_request(
        db,
        request_id,
        data.model_dump(exclude_unset=True),
        admin.id
    )
