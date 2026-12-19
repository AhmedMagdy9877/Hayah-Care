from datetime import date, datetime, time, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.areas import repository as area_repository
from app.auth import repository as admin_repository
from app.care_services import repository as service_repository
from app.catalog.models import ServiceAreaPrice
from app.staff import service as staff_service
from app.scheduling import service as scheduling
from app.core.config import settings
from app.core.exceptions import (
    AdminUserNotFoundError,
    AreaNotFoundError,
    InvalidStatusTransitionError,
    RequestNotFoundError,
    ServiceNotAvailableError,
    ServiceNotFoundError,
)
from app.customers import repository as customer_repository
from app.service_requests import repository
from app.service_requests.models import RequestSource, RequestStatus

LOCAL_TZ = ZoneInfo(settings.APP_TIMEZONE)

S = RequestStatus

# who can go where. completed / cancelled / rejected are terminal.
ALLOWED_TRANSITIONS: dict[RequestStatus, set[RequestStatus]] = {
    S.new: {S.contacted, S.confirmed, S.cancelled, S.rejected},
    S.contacted: {S.confirmed, S.cancelled, S.rejected},
    S.confirmed: {S.in_progress, S.completed, S.cancelled},
    S.in_progress: {S.completed, S.cancelled},
    S.completed: set(),
    S.cancelled: set(),
    S.rejected: set(),
}


# ------------------------------------------------------------------
# Public
# ------------------------------------------------------------------
def create_request(db: Session, data: dict):
    """
    ONE transaction: customer (get-or-create) + request + first history row.
    Either all of it is saved, or none.
    """
    try:
        service = service_repository.get_by_id(db, data["service_id"])

        if service is None:
            raise ServiceNotFoundError("Service does not exist")

        if not service.is_active:
            raise ServiceNotAvailableError(
                "This service is not currently available"
            )

        area_id = data.get("area_id")

        if area_id is not None and area_repository.get_by_id(db, area_id) is None:
            raise AreaNotFoundError("Area does not exist")

        if data.get("preferred_staff_id") is not None:
            staff_service.validate_preferred(db, data["preferred_staff_id"], service.id)

        customer = customer_repository.get_or_create(
            db, data["phone"], data["name"]
        )

        price = service.price
        override = db.get(ServiceAreaPrice, (service.id, area_id)) if area_id is not None else None

        request = repository.create(db, {
            "customer_id": customer.id,
            "requester_name": data["name"],

            "service_id": service.id,
            # snapshot: later price edits must not change this request
            "service_title_snapshot": service.title_ar,
            "price_amount_snapshot": override.amount if override else (price.amount if price else None),
            "price_unit_snapshot": price.unit if price else None,

            "area_id": area_id,
            "area_text": data["area_text"],
            "preferred_staff_id": data.get("preferred_staff_id"),
            "address_details": data.get("address_details"),
            "location_url": data.get("location_url"),

            "preferred_date": data.get("preferred_date"),
            "preferred_time": data.get("preferred_time"),
            "payment_method": data.get("payment_method") or "cash",
            "payment_status": (
                "pending_verification"
                if (data.get("payment_method") == "online" and data.get("payment_reference"))
                else "unpaid"
            ),
            "payment_reference": data.get("payment_reference") if data.get("payment_method") == "online" else None,
            "details": data.get("details"),

            "consent_accepted": True,
            "consent_text_version": settings.CONSENT_TEXT_VERSION,

            "status": RequestStatus.new,
            "source": RequestSource.web_form,
        })

        repository.add_history(
            db, request.id, None, RequestStatus.new, None, None
        )

        db.commit()
        db.refresh(request)

        return request

    except Exception:
        db.rollback()
        raise


# ------------------------------------------------------------------
# Admin
# ------------------------------------------------------------------
def get_request(db: Session, request_id: int):
    request = repository.get_by_id(db, request_id)

    if request is None:
        raise RequestNotFoundError(f"Request {request_id} does not exist")

    return request


def _day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=LOCAL_TZ)


def get_all_requests(
    db: Session,
    page: int,
    page_size: int,
    status: RequestStatus | None,
    service_id: int | None,
    assigned_to: int | None,
    date_from: date | None,
    date_to: date | None,
    search: str | None,
    sort_by: str,
    order: str
):
    # "from 1 Dec to 5 Dec" means whole days in LOCAL time (Cairo), inclusive
    created_from = _day_start(date_from) if date_from else None
    created_before = _day_start(date_to + timedelta(days=1)) if date_to else None

    requests, total = repository.get_all(
        db,
        page,
        page_size,
        status,
        service_id,
        assigned_to,
        created_from,
        created_before,
        search,
        sort_by,
        order
    )

    return {
        "items": requests,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": ceil(total / page_size) if total else 0
    }


def change_status(
    db: Session,
    request_id: int,
    new_status: RequestStatus,
    note: str | None,
    admin_id: int
):
    try:
        request = repository.get_by_id_for_update(db, request_id)

        if request is None:
            raise RequestNotFoundError(f"Request {request_id} does not exist")

        old_status = request.status

        if new_status not in ALLOWED_TRANSITIONS[old_status]:
            allowed = ", ".join(
                s.value for s in sorted(ALLOWED_TRANSITIONS[old_status], key=lambda s: s.value)
            ) or "none (final status)"

            raise InvalidStatusTransitionError(
                f"Cannot change status from '{old_status.value}' to "
                f"'{new_status.value}'. Allowed: {allowed}"
            )

        if request.staff_id is not None and new_status in scheduling.BLOCKING and old_status not in scheduling.BLOCKING:
            scheduling.check_assignment(db, request, request.staff_id, request.scheduled_at, request.duration_minutes)

        repository.set_status(db, request, new_status)

        repository.add_history(
            db, request.id, old_status, new_status, admin_id, note
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    return get_request(db, request_id)


def update_request(db: Session, request_id: int, data: dict, admin_id: int):
    request = repository.get_by_id_for_update(db, request_id)
    if request is None:
        raise RequestNotFoundError(f"Request {request_id} does not exist")

    if not data:
        return request

    assignee = data.get("assigned_to")

    if assignee is not None:
        admin = admin_repository.get_by_id(db, assignee)

        if admin is None or not admin.is_active:
            raise AdminUserNotFoundError(
                f"Admin user {assignee} does not exist or is disabled"
            )

    try:
        if "scheduled_at" in data and request.staff_id is not None:
            scheduling.check_assignment(db, request, request.staff_id, data["scheduled_at"], request.duration_minutes)
        changed_time = "scheduled_at" in data and data["scheduled_at"] != request.scheduled_at
        repository.update(db, request, data)
        if changed_time and request.status == RequestStatus.confirmed:
            repository.add_history(db, request.id, request.status, request.status, admin_id, "تم تحديث الموعد.")
        db.commit()

    except Exception:
        db.rollback()
        raise

    return get_request(db, request_id)


def get_stats(db: Session):
    counts = {status: count for status, count in repository.count_by_status(db)}

    # zero-fill so the dashboard always gets every status key
    by_status = {status: counts.get(status, 0) for status in RequestStatus}

    by_service = [
        {"service_id": row.id, "title_ar": row.title_ar, "count": row.count}
        for row in repository.count_by_service(db)
    ]

    return {
        "total": sum(by_status.values()),
        "by_status": by_status,
        "by_service": by_service
    }
