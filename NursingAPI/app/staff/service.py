from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.areas.models import Area
from app.care_services.models import CareService
from app.core.config import settings
from app.core.domain_errors import DomainError
from app.staff.models import StaffAvailability, StaffCredential, StaffMember, StaffTimeOff

LOCAL_TZ = ZoneInfo(settings.APP_TIMEZONE)


def now_local():
    return datetime.now(LOCAL_TZ)


def _query():
    return select(StaffMember).options(
        selectinload(StaffMember.credentials), selectinload(StaffMember.services),
        selectinload(StaffMember.areas), selectinload(StaffMember.availability),
        selectinload(StaffMember.time_off),
    ).execution_options(populate_existing=True)


def get(db: Session, staff_id: int):
    if staff_id > 2147483647:
        raise DomainError(404, "STAFF_NOT_FOUND", "الشخص غير موجود.")
    member = db.scalar(_query().where(StaffMember.id == staff_id))
    if member is None:
        raise DomainError(404, "STAFF_NOT_FOUND", "الشخص غير موجود.")
    return member


def visible(member):
    return member.is_active and member.is_verified and member.is_public and member.consent_recorded_at is not None


def blocked_staff_ids(db: Session, at: datetime):
    from app.scheduling.service import blocked_staff_ids as blocked
    return blocked(db, at)


def available_at(member, at: datetime, blocked=False):
    if not visible(member) or blocked:
        return False
    local = at.astimezone(LOCAL_TZ)
    slot = any(s.weekday == local.isoweekday() and s.start_time <= local.time() < s.end_time
               for s in member.availability)
    return slot and not any(t.starts_at <= at < t.ends_at for t in member.time_off)


def public_item(member, at, blocked=False):
    bio = member.bio_ar
    return {
        "id": member.id, "kind": member.kind, "display_name": member.display_name,
        "specialty": member.specialty, "years_experience": member.years_experience,
        "photo_url": member.photo_url, "short_bio": bio[:140] if bio else None,
        "available_now": available_at(member, at, blocked),
    }


def public_list(db: Session, service_id: int | None, area_id: int | None, availability: str, at=None):
    at = at or now_local()
    members = db.scalars(_query().where(
        StaffMember.is_active.is_(True), StaffMember.is_verified.is_(True),
        StaffMember.is_public.is_(True), StaffMember.consent_recorded_at.is_not(None)
    )).all()
    blocked = blocked_staff_ids(db, at)
    items = []
    for member in members:
        if service_id is not None and not any(s.id == service_id and s.is_active for s in member.services):
            continue
        if area_id is not None and member.areas and not any(a.id == area_id for a in member.areas):
            continue
        item = public_item(member, at, member.id in blocked)
        if availability == "now" and not item["available_now"]:
            continue
        items.append(item)
    return sorted(items, key=lambda x: (not x["available_now"], x["display_name"], x["id"]))[:12]


def public_detail(db: Session, staff_id: int):
    member = get(db, staff_id)
    if not visible(member):
        raise DomainError(404, "STAFF_NOT_FOUND", "الشخص غير موجود.")
    at = now_local()
    item = public_item(member, at, member.id in blocked_staff_ids(db, at))
    item.update(
        bio_ar=member.bio_ar,
        credentials=[{"title": c.title, "institution": c.institution, "year": c.year} for c in member.credentials],
        services=[{"id": s.id, "title_ar": s.title_ar} for s in member.services if s.is_active],
        areas=[{"id": a.id, "name_ar": a.name_ar} for a in member.areas if a.is_active],
    )
    return item


def validate_preferred(db: Session, staff_id: int, service_id: int):
    try:
        member = get(db, staff_id)
    except DomainError:
        member = None
    if member is None or not visible(member) or not any(s.id == service_id for s in member.services):
        raise DomainError(422, "INVALID_PREFERRED_STAFF", "الترشيح غير متاح لهذه الخدمة.",
                          fields={"preferred_staff_id": "اختر شخصًا متاحًا لهذه الخدمة."})


def admin_list(db: Session, kind=None, active=None, public=None, search=None):
    query = select(StaffMember)
    if kind is not None:
        query = query.where(StaffMember.kind == kind)
    if active is not None:
        query = query.where(StaffMember.is_active == active)
    if public is not None:
        query = query.where(StaffMember.is_public == public)
    if search:
        query = query.where(StaffMember.display_name.ilike("%" + search + "%") |
                            StaffMember.full_name.ilike("%" + search + "%"))
    return db.scalars(query.order_by(StaffMember.display_name, StaffMember.id)).all()


def admin_detail(member):
    fields = ("id", "kind", "full_name", "display_name", "specialty", "years_experience",
              "bio_ar", "photo_url", "private_phone", "is_active", "is_verified",
              "is_public", "consent_recorded_at")
    result = {key: getattr(member, key) for key in fields}
    result.update(
        consent_confirmed=member.consent_recorded_at is not None,
        credentials=member.credentials, service_ids=[s.id for s in member.services],
        area_ids=[a.id for a in member.areas], availability=member.availability,
        time_off=sorted(member.time_off, key=lambda t: t.starts_at),
    )
    return result


def _publication(is_public, is_verified, consent_at):
    if is_public and not (is_verified and consent_at):
        raise DomainError(409, "STAFF_PUBLICATION_REQUIRES_CONSENT",
                          "يلزم تأكيد المؤهلات وموافقة الشخص قبل نشر الملف.")


def create(db: Session, data: dict):
    consent = data.pop("consent_confirmed", False)
    consent_at = datetime.now(timezone.utc) if consent else None
    _publication(data.get("is_public"), data.get("is_verified"), consent_at)
    member = StaffMember(**data, consent_recorded_at=consent_at)
    db.add(member)
    db.commit()
    return admin_detail(get(db, member.id))


def update(db: Session, staff_id: int, data: dict):
    member = get(db, staff_id)
    if data.pop("consent_confirmed", False) and member.consent_recorded_at is None:
        consent_at = datetime.now(timezone.utc)
    else:
        consent_at = member.consent_recorded_at
    public = data.get("is_public") if data.get("is_public") is not None else member.is_public
    verified = data.get("is_verified") if data.get("is_verified") is not None else member.is_verified
    _publication(public, verified, consent_at)
    for key, value in data.items():
        if value is not None or key in ("specialty", "years_experience", "bio_ar", "photo_url", "private_phone"):
            setattr(member, key, value)
    member.consent_recorded_at = consent_at
    db.commit()
    return admin_detail(get(db, staff_id))


def replace_credentials(db: Session, staff_id: int, items):
    member = get(db, staff_id)
    member.credentials = [StaffCredential(**item.model_dump()) for item in items]
    db.commit()
    return admin_detail(get(db, staff_id))["credentials"]


def replace_links(db: Session, staff_id: int, ids: list[int], kind: str):
    member = get(db, staff_id)
    model = CareService if kind == "services" else Area
    if len(ids) != len(set(ids)) or any(i <= 0 or i > (2147483647 if kind == "services" else 32767) for i in ids):
        raise DomainError(422, "INVALID_LINKS", "راجع العناصر المختارة.")
    rows = db.scalars(select(model).where(model.id.in_(ids))).all() if ids else []
    if len(rows) != len(ids):
        raise DomainError(422, "INVALID_LINKS", "أحد العناصر غير موجود.")
    setattr(member, kind, list(rows))
    db.commit()
    return ids


def replace_availability(db: Session, staff_id: int, items):
    member = get(db, staff_id)
    ordered = sorted(items, key=lambda s: (s.weekday, s.start_time))
    for previous, current in zip(ordered, ordered[1:]):
        if previous.weekday == current.weekday and current.start_time < previous.end_time:
            raise DomainError(422, "OVERLAPPING_SLOTS", "فترات التوفر في اليوم نفسه متداخلة.")
    member.availability = [StaffAvailability(**item.model_dump()) for item in items]
    db.commit()
    return admin_detail(get(db, staff_id))["availability"]


def add_time_off(db: Session, staff_id: int, data: dict):
    get(db, staff_id)
    item = StaffTimeOff(staff_id=staff_id, **data)
    db.add(item)
    db.commit()
    return item


def delete_time_off(db: Session, staff_id: int, time_off_id: int):
    item = db.get(StaffTimeOff, time_off_id)
    if item is None or item.staff_id != staff_id:
        raise DomainError(404, "TIME_OFF_NOT_FOUND", "فترة الإجازة غير موجودة.")
    db.delete(item)
    db.commit()
