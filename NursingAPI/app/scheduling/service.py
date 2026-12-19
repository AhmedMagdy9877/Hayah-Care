from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.care_services.models import CareService
from app.core.domain_errors import DomainError
from app.service_requests.models import RequestStatus, ServiceRequest
from app.service_requests import repository as requests
from app.staff.models import StaffMember
from app.staff.service import LOCAL_TZ, now_local

BLOCKING = (RequestStatus.confirmed, RequestStatus.in_progress)
UTC = timezone.utc


def effective_duration(duration, service_duration):
    return duration if duration is not None else (service_duration if service_duration is not None else 60)


def end_at(start, duration):
    return start.astimezone(UTC) + timedelta(minutes=duration)


def overlaps(start, end, other_start, other_end):
    return start < other_end and other_start < end


def availability_reason(member, starts, ends):
    starts, ends = starts.astimezone(UTC), ends.astimezone(UTC)
    if any(overlaps(starts, ends, t.starts_at, t.ends_at) for t in member.time_off):
        return "time_off"
    first = starts.astimezone(LOCAL_TZ).date()
    last = ends.astimezone(LOCAL_TZ).date()
    intervals = []
    day = first
    while day <= last:
        for slot in member.availability:
            if slot.weekday == day.isoweekday():
                a = datetime.combine(day, slot.start_time, LOCAL_TZ).astimezone(UTC)
                b = datetime.combine(day, slot.end_time, LOCAL_TZ).astimezone(UTC)
                intervals.append((a, b))
        day += timedelta(days=1)
    cursor = starts
    for a, b in sorted(intervals):
        if a > cursor:
            break
        if b > cursor:
            cursor = b
        if cursor >= ends:
            return None
    return "outside_availability"


def _blocking_rows(db: Session, staff_id=None, starts=None, ends=None, exclude=None):
    query = select(ServiceRequest.id, ServiceRequest.staff_id, ServiceRequest.scheduled_at,
                   ServiceRequest.duration_minutes, CareService.default_duration_minutes).join(
        CareService, CareService.id == ServiceRequest.service_id
    ).where(ServiceRequest.status.in_(BLOCKING), ServiceRequest.staff_id.is_not(None),
            ServiceRequest.scheduled_at.is_not(None))
    if staff_id is not None:
        query = query.where(ServiceRequest.staff_id == staff_id)
    if starts is not None:
        query = query.where(ServiceRequest.scheduled_at >= starts - timedelta(days=1))
    if ends is not None:
        query = query.where(ServiceRequest.scheduled_at < ends)
    if exclude is not None:
        query = query.where(ServiceRequest.id != exclude)
    return db.execute(query).all()


def _interval(row):
    return row.scheduled_at, end_at(row.scheduled_at, effective_duration(row.duration_minutes, row.default_duration_minutes))


def blocked_staff_ids(db: Session, at: datetime):
    rows = _blocking_rows(db, starts=at, ends=at + timedelta(microseconds=1))
    return {row.staff_id for row in rows if _interval(row)[0] <= at < _interval(row)[1]}


def check_assignment(db: Session, request, staff_id, starts, duration, override=False, reason=None):
    if staff_id is None:
        return None
    if starts is None or starts.tzinfo is None:
        raise DomainError(422, "SCHEDULE_REQUIRED", "حدد موعدًا مع المنطقة الزمنية.",
                          fields={"scheduled_at": "الموعد مطلوب عند إسناد شخص."})
    member = db.scalar(select(StaffMember).where(StaffMember.id == staff_id).with_for_update()
                       .execution_options(populate_existing=True))
    if member is None or not member.is_active or not any(s.id == request.service_id for s in member.services):
        raise DomainError(409, "STAFF_NOT_QUALIFIED", "الشخص غير نشط أو لا يقدم هذه الخدمة.")
    duration = effective_duration(duration, request.service.default_duration_minutes)
    ends = end_at(starts, duration)
    conflicts = []
    for row in _blocking_rows(db, staff_id, starts, ends, request.id):
        a, b = _interval(row)
        if overlaps(starts, ends, a, b):
            conflicts.append({"request_id": row.id, "starts_at": a.isoformat(), "ends_at": b.isoformat()})
    unavailable = availability_reason(member, starts, ends)
    if conflicts or unavailable:
        if override and reason and reason.strip():
            return "تم تجاوز تعارض الجدول أو التوفر: " + reason.strip()
        if conflicts:
            raise DomainError(409, "STAFF_CONFLICT", "لدى الشخص زيارة أخرى في هذا الوقت.", conflicts=conflicts)
        raise DomainError(409, "STAFF_UNAVAILABLE", "الموعد خارج فترات التوفر أو أثناء الغياب.", reason=unavailable)
    return None


def assign(db: Session, request_id: int, data: dict, admin_id: int, manager_override=False):
    try:
        request = requests.get_by_id_for_update(db, request_id)
        if request is None:
            raise DomainError(404, "REQUEST_NOT_FOUND", "الطلب غير موجود.")
        if data.get("override") and not manager_override:
            raise DomainError(403, "OVERRIDE_REQUIRES_MANAGER", "استخدم إجراء التجاوز المخصص للإدارة.")
        staff_id, starts = data["staff_id"], data["scheduled_at"]
        duration = data.get("duration_minutes", request.duration_minutes)
        note = check_assignment(db, request, staff_id, starts, duration,
                                manager_override and data.get("override", False), data.get("override_reason"))
        changed = (request.staff_id, request.scheduled_at, request.duration_minutes) != (staff_id, starts, duration)
        request.staff_id, request.scheduled_at, request.duration_minutes = staff_id, starts, duration
        if note or (changed and request.status == RequestStatus.confirmed):
            requests.add_history(db, request.id, request.status, request.status, admin_id,
                                 note or "تم تحديث الإسناد أو الموعد.")
        db.commit()
    except Exception:
        db.rollback()
        raise
    return requests.get_by_id(db, request_id)


def _visit(request):
    starts = request.scheduled_at
    duration = effective_duration(request.duration_minutes, request.service.default_duration_minutes)
    member = request.staff_member
    return {
        "request_id": request.id, "starts_at": starts,
        "ends_at": end_at(starts, duration) if starts else None,
        "status": request.status, "service_title": request.service_title_snapshot,
        "area_text": request.area_text, "address_details": request.address_details,
        "customer_name": request.requester_name, "customer_phone": request.customer.phone,
        "staff": {"id": member.id, "display_name": member.display_name} if member else None,
    }


def schedule(db: Session, date_from: date | None, date_to: date | None, staff_id=None, status=None):
    first = date_from or now_local().date()
    last = date_to or first + timedelta(days=6)
    if last < first or (last - first).days > 30:
        raise DomainError(422, "INVALID_DATE_RANGE", "اختر نطاقًا من يوم واحد إلى 31 يومًا.")
    lower = datetime.combine(first, time.min, LOCAL_TZ).astimezone(UTC)
    upper = datetime.combine(last + timedelta(days=1), time.min, LOCAL_TZ).astimezone(UTC)
    base = select(ServiceRequest).options(
        selectinload(ServiceRequest.customer), selectinload(ServiceRequest.service),
        selectinload(ServiceRequest.staff_member)
    )
    if staff_id is not None:
        base = base.where(ServiceRequest.staff_id == staff_id)
    if status is not None:
        base = base.where(ServiceRequest.status == status)
    visits = db.scalars(base.where(ServiceRequest.scheduled_at >= lower, ServiceRequest.scheduled_at < upper)
                        .order_by(ServiceRequest.scheduled_at, ServiceRequest.id)).all()
    groups = {(first + timedelta(days=i)): [] for i in range((last - first).days + 1)}
    for request in visits:
        groups[request.scheduled_at.astimezone(LOCAL_TZ).date()].append(_visit(request))
    unassigned_query = base.where(
        ServiceRequest.status.in_((RequestStatus.new, RequestStatus.contacted, RequestStatus.confirmed)),
        or_(ServiceRequest.staff_id.is_(None), ServiceRequest.scheduled_at.is_(None))
    ).order_by(ServiceRequest.created_at.desc(), ServiceRequest.id.desc())
    unassigned = db.scalars(unassigned_query).all()
    return {"days": [{"date": day, "visits": rows} for day, rows in groups.items()],
            "unassigned": [_visit(request) for request in unassigned]}


def free_slots(db: Session, staff_id: int, day: date, service_id: int):
    member = db.get(StaffMember, staff_id)
    service = db.get(CareService, service_id)
    if member is None or service is None:
        raise DomainError(404, "SLOT_RESOURCE_NOT_FOUND", "الشخص أو الخدمة غير موجود.")
    if not member.is_active or not any(s.id == service_id for s in member.services):
        return []
    duration = effective_duration(None, service.default_duration_minutes)
    lower = datetime.combine(day, time.min, LOCAL_TZ).astimezone(UTC)
    upper = datetime.combine(day + timedelta(days=2), time.min, LOCAL_TZ).astimezone(UTC)
    blocks = [_interval(row) for row in _blocking_rows(db, staff_id, lower, upper)]
    result = []
    for slot in member.availability:
        if slot.weekday != day.isoweekday():
            continue
        start = datetime.combine(day, slot.start_time, LOCAL_TZ).astimezone(UTC)
        limit = datetime.combine(day, slot.end_time, LOCAL_TZ).astimezone(UTC)
        while start < limit:
            end = end_at(start, duration)
            if availability_reason(member, start, end) is None and not any(overlaps(start, end, a, b) for a, b in blocks):
                result.append(start.astimezone(LOCAL_TZ).isoformat())
            start += timedelta(minutes=15)
    return sorted(result)
