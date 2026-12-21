from sqlalchemy import Text, select

from app.patient_care.models import CareAccount, CareEntry, Patient, PatientAccess


def add(db, model, **values):
    row = model(**values)
    db.add(row)
    db.flush()
    return row


def account_by_email(db, email):
    from sqlalchemy import func
    return db.scalar(select(CareAccount).where(func.lower(CareAccount.email) == email.lower()))


def account_by_username(db, username):
    from sqlalchemy import func
    return db.scalar(select(CareAccount).where(CareAccount.username.is_not(None), func.lower(CareAccount.username) == username.lower()))


def account_by_login(db, identifier):
    from sqlalchemy import func, or_
    key = (identifier or '').strip().lower()
    if not key:
        return None
    return db.scalar(select(CareAccount).where(or_(func.lower(CareAccount.email) == key, func.lower(CareAccount.username) == key)))


def patient(db, patient_id, lock=False):
    statement = select(Patient).where(Patient.id == patient_id)
    if lock:
        statement = statement.with_for_update()
    return db.scalar(statement)


def access(db, patient_id, account_id):
    return db.get(PatientAccess, (patient_id, account_id))


def current_entries(db, patient_id, kind=None, start=None, end=None, search=''):
    superseded = select(CareEntry.supersedes_id).where(CareEntry.supersedes_id.is_not(None))
    query = select(CareEntry).where(CareEntry.patient_id == patient_id, CareEntry.id.not_in(superseded))
    if kind:
        query = query.where(CareEntry.kind == kind)
    if start:
        query = query.where(CareEntry.observed_at >= start)
    if end:
        query = query.where(CareEntry.observed_at < end)
    if search:
        query = query.where(CareEntry.data.cast(Text).icontains(search, autoescape=True))
    return db.scalars(query.order_by(CareEntry.observed_at, CareEntry.created_at)).all()
