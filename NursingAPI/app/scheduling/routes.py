from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentAdmin, get_current_admin, require_manager
from app.core.database import get_db
from app.scheduling import service
from app.scheduling.schemas import Assignment, ScheduleResponse
from app.service_requests.models import RequestStatus
from app.service_requests.notifications import (
    send_request_update_customer_sms,
    send_request_update_telegram,
)
from app.service_requests.schemas import ServiceRequestDetail

router = APIRouter(tags=["Admin · Schedule"], dependencies=[Depends(get_current_admin)])
manager_router = APIRouter(tags=["Admin · Schedule"], dependencies=[Depends(require_manager)])


@router.get("/schedule/", response_model=ScheduleResponse)
def schedule(date_from: date | None = None, date_to: date | None = None,
             staff_id: int | None = Query(default=None, gt=0, le=2147483647),
             status: RequestStatus | None = None, db: Session = Depends(get_db)):
    return service.schedule(db, date_from, date_to, staff_id, status)


@router.patch("/requests/{request_id}/assignment", response_model=ServiceRequestDetail)
def assignment(
    request_id: int,
    data: Assignment,
    admin: CurrentAdmin,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    updated = service.assign(db, request_id, data.model_dump(exclude_unset=True), admin.id)
    background_tasks.add_task(
        send_request_update_telegram,
        updated.id,
        updated.service_title_snapshot,
        updated.area_text,
        updated.status.value,
        "إسناد زيارة",
        updated.scheduled_at,
        updated.staff_member.display_name if updated.staff_member else None,
    )
    if updated.staff_member is not None:
        background_tasks.add_task(
            send_request_update_customer_sms,
            updated.customer.phone,
            updated.id,
            updated.service_title_snapshot,
            updated.status.value,
            updated.scheduled_at,
            updated.staff_member.display_name,
            updated.final_price,
            "assignment",
        )
    return updated


@manager_router.patch("/requests/{request_id}/assignment/override", response_model=ServiceRequestDetail)
def assignment_override(
    request_id: int,
    data: Assignment,
    admin: CurrentAdmin,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    updated = service.assign(db, request_id, data.model_dump(exclude_unset=True), admin.id, manager_override=True)
    background_tasks.add_task(
        send_request_update_telegram,
        updated.id,
        updated.service_title_snapshot,
        updated.area_text,
        updated.status.value,
        "إسناد زيارة (تجاوز)",
        updated.scheduled_at,
        updated.staff_member.display_name if updated.staff_member else None,
    )
    if updated.staff_member is not None:
        background_tasks.add_task(
            send_request_update_customer_sms,
            updated.customer.phone,
            updated.id,
            updated.service_title_snapshot,
            updated.status.value,
            updated.scheduled_at,
            updated.staff_member.display_name,
            updated.final_price,
            "assignment",
        )
    return updated


@router.get("/staff/{staff_id}/free-slots/", response_model=list[str])
def free_slots(staff_id: int = Path(gt=0, le=2147483647), date: date = Query(),
               service_id: int = Query(gt=0, le=2147483647), db: Session = Depends(get_db)):
    return service.free_slots(db, staff_id, date, service_id)
