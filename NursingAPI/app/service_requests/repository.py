from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.care_services.models import CareService
from app.customers.models import Customer
from app.service_requests.models import (
    RequestStatus,
    RequestStatusHistory,
    ServiceRequest,
)


def create(db: Session, data: dict):
    request = ServiceRequest(**data)

    db.add(request)
    db.flush()

    return request


def add_history(
    db: Session,
    request_id: int,
    from_status: RequestStatus | None,
    to_status: RequestStatus,
    changed_by: int | None,
    note: str | None
):
    entry = RequestStatusHistory(
        request_id=request_id,
        from_status=from_status,
        to_status=to_status,
        changed_by=changed_by,
        note=note
    )

    db.add(entry)
    db.flush()

    return entry


def get_by_id(db: Session, request_id: int):
    statement = (
        select(ServiceRequest)
        .options(
            selectinload(ServiceRequest.customer),
            selectinload(ServiceRequest.history),
            selectinload(ServiceRequest.preferred_staff),
            selectinload(ServiceRequest.staff_member)
        )
        .where(ServiceRequest.id == request_id)
        .execution_options(populate_existing=True)
    )

    return db.scalars(statement).first()


def get_by_id_for_update(db: Session, request_id: int):
    """SELECT ... FOR UPDATE: two admins can't change the same request's status at once."""
    statement = (
        select(ServiceRequest)
        .where(ServiceRequest.id == request_id)
        .with_for_update()
    )

    return db.scalars(statement).first()


SORT_COLUMNS = {
    "id": ServiceRequest.id,
    "created_at": ServiceRequest.created_at,
    "preferred_date": ServiceRequest.preferred_date,
    "scheduled_at": ServiceRequest.scheduled_at,
    "status": ServiceRequest.status,
}


def _conditions(
    status: RequestStatus | None,
    service_id: int | None,
    assigned_to: int | None,
    created_from: datetime | None,
    created_before: datetime | None,
    search: str | None
):
    """Built ONCE and reused by the page query AND the count query."""
    conditions = []

    if status is not None:
        conditions.append(ServiceRequest.status == status)

    if service_id is not None:
        conditions.append(ServiceRequest.service_id == service_id)

    if assigned_to is not None:
        conditions.append(ServiceRequest.assigned_to == assigned_to)

    if created_from is not None:
        conditions.append(ServiceRequest.created_at >= created_from)

    if created_before is not None:
        conditions.append(ServiceRequest.created_at < created_before)

    if search:
        pattern = f"%{search}%"

        conditions.append(
            or_(
                ServiceRequest.requester_name.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Customer.phone.like(pattern)
            )
        )

    return conditions


def get_all(
    db: Session,
    page: int,
    page_size: int,
    status: RequestStatus | None,
    service_id: int | None,
    assigned_to: int | None,
    created_from: datetime | None,
    created_before: datetime | None,
    search: str | None,
    sort_by: str,
    order: str
):
    conditions = _conditions(
        status, service_id, assigned_to, created_from, created_before, search
    )

    count_statement = (
        select(func.count())
        .select_from(ServiceRequest)
        .join(ServiceRequest.customer)
        .where(*conditions)
    )

    total = db.scalar(count_statement) or 0

    # Sorting: whitelist allowed columns (never trust a column name from the client)
    sort_column = SORT_COLUMNS[sort_by]

    direction = sort_column.desc() if order == "desc" else sort_column.asc()

    statement = (
        select(ServiceRequest)
        .join(ServiceRequest.customer)
        .options(selectinload(ServiceRequest.customer))
        .where(*conditions)
        .order_by(direction.nulls_last(), ServiceRequest.id.desc())  # id = stable paging
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    return db.scalars(statement).all(), total


def set_status(db: Session, request: ServiceRequest, status: RequestStatus):
    request.status = status

    db.flush()
    return request


def update(db: Session, request: ServiceRequest, data: dict):
    for key, value in data.items():
        setattr(request, key, value)

    db.flush()
    return request


def count_by_status(db: Session):
    statement = (
        select(ServiceRequest.status, func.count(ServiceRequest.id))
        .group_by(ServiceRequest.status)
    )

    return db.execute(statement).all()


def count_by_service(db: Session):
    # OUTER JOIN: services with zero requests still appear (count = 0)
    statement = (
        select(
            CareService.id,
            CareService.title_ar,
            func.count(ServiceRequest.id).label("count")
        )
        .outerjoin(ServiceRequest, ServiceRequest.service_id == CareService.id)
        .group_by(CareService.id, CareService.title_ar)
        .order_by(func.count(ServiceRequest.id).desc(), CareService.id)
    )

    return db.execute(statement).all()
