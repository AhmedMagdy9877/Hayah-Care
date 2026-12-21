from datetime import datetime, time, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.auth.models import AdminRole, AdminUser
from app.core.config import settings
from app.core.domain_errors import DomainError
from app.core.security import hash_password
from app.patient_care import repository as repo
from app.patient_care.models import CareAccount, CareAppointment, CareAudit, CareDocument, CareEntry, CareNotification, CareShift, CareTreatment, Patient, PatientAccess

FAMILY = {'patient', 'family'}
CLINICAL = {'nurse', 'doctor', 'therapist'}
PERMISSION = {'daily': 'reports', 'handover': 'reports', 'vital': 'monitoring', 'fluid': 'monitoring', 'medication': 'treatments', 'physiotherapy': 'reports'}


def serialize(row, fields=None):
    names = fields or [column.name for column in row.__table__.columns]
    return jsonable_encoder({key: getattr(row, key) for key in names})


def commit(db):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError(409, 'CONFLICT', 'The record conflicts with an existing record. Refresh and try again.') from exc
    except Exception:
        db.rollback()
        raise


def audit(db, actor, action, resource, patient_id=None, before=None, after=None, reason=None):
    return repo.add(db, CareAudit, patient_id=patient_id, actor=actor['key'], actor_name=actor['name'], action=action,
                    resource=resource, before=jsonable_encoder(before), after=jsonable_encoder(after), reason=reason)


def manager(actor):
    if actor['role'] != 'admin':
        raise DomainError(403, 'FORBIDDEN', 'Administration access is required.')


def authorize(db, actor, patient_id, permission, write=False):
    row = repo.patient(db, patient_id)
    if not row:
        raise DomainError(404, 'NOT_FOUND', 'Patient not found.')
    if actor['role'] == 'admin':
        return row
    link = repo.access(db, patient_id, actor['id'])
    if not link or not link.is_active or permission not in link.permissions:
        audit(db, actor, 'access_denied', permission, patient_id)
        commit(db)
        raise DomainError(404, 'NOT_FOUND', 'Patient not found or access is not permitted.')
    if write and actor['role'] in FAMILY and permission != 'appointments':
        audit(db, actor, 'write_denied', permission, patient_id)
        commit(db)
        raise DomainError(403, 'FORBIDDEN', 'Clinical records are read-only for family and patient accounts.')
    return row


def notification_permission(event):
    if event in ('daily_report', 'handover_report', 'therapy_report', 'report_submitted'):
        return 'reports'
    if event in ('important_update', 'monitoring_due'):
        return 'monitoring'
    if event == 'results_uploaded':
        return 'documents'
    if event.startswith('roster'):
        return 'roster'
    if event == 'treatment_changed':
        return 'treatments'
    if event in ('nurse_assigned', 'profile_updated'):
        return 'profile'
    return 'appointments'


def notification_visible(db, actor, notification):
    if actor['role'] == 'admin':
        return True
    link = repo.access(db, notification.patient_id, actor['id'])
    return bool(link and link.is_active and notification_permission(notification.event) in link.permissions)


def notify(db, patient_id, event, event_key=None, extra=(), clinical_only=False):
    recipients = {f'admin:{value}' for value in db.scalars(select(AdminUser.id).where(AdminUser.is_active.is_(True), AdminUser.role.in_([AdminRole.owner, AdminRole.admin])))}
    links = db.scalars(select(PatientAccess).join(CareAccount).where(PatientAccess.patient_id == patient_id, PatientAccess.is_active.is_(True), CareAccount.is_active.is_(True))).all()
    required = notification_permission(event)
    recipients.update(f'care:{link.account_id}' for link in links if required in link.permissions and (not clinical_only or db.get(CareAccount, link.account_id).role not in FAMILY))
    recipients.update(extra)
    key = event_key or str(uuid4())
    for recipient in recipients:
        if not db.scalar(select(CareNotification.id).where(CareNotification.recipient == recipient, CareNotification.event_key == key)):
            repo.add(db, CareNotification, patient_id=patient_id, recipient=recipient, event=event, event_key=key)


def create_account(db, actor, data):
    manager(actor)
    email = data.email or f"{data.username}@users.amancare.local"
    if data.username and repo.account_by_username(db, data.username):
        raise DomainError(409, 'USERNAME_EXISTS', 'This username already exists.')
    if repo.account_by_email(db, email):
        raise DomainError(409, 'EMAIL_EXISTS', 'This account already exists.')
    values = data.model_dump(exclude={'password'})
    values['email'] = email
    row = repo.add(db, CareAccount, **values, password_hash=hash_password(data.password))
    audit(db, actor, 'create_account', str(row.id), after=serialize(row, ['id', 'email', 'username', 'full_name', 'role', 'is_active']))
    commit(db)
    return row


def list_patients(db, actor, search=''):
    query = select(Patient)
    if actor['role'] != 'admin':
        query = query.join(PatientAccess).where(PatientAccess.account_id == actor['id'], PatientAccess.is_active.is_(True))
    if search:
        query = query.where(Patient.full_name.ilike('%' + search.replace('%', r'\%').replace('_', r'\_') + '%'))
    rows = db.scalars(query.order_by(Patient.full_name).limit(200)).all()
    for row in rows:
        audit(db, actor, 'read_patient_list', str(row.id), row.id)
    commit(db)
    fields = ['id', 'full_name', 'age']
    if actor['role'] == 'admin':
        fields += ['current_condition', 'diagnosis', 'diagnosis_approved_by', 'diagnosis_approved_at']
    return [serialize(row, fields) for row in rows]


def patient_detail(db, actor, patient_id):
    patient = authorize(db, actor, patient_id, 'profile')
    fields = ['id', 'full_name', 'age'] if actor['role'] in FAMILY else None
    result = serialize(patient, fields)
    if actor['role'] != 'admin':
        result.pop('internal_notes', None)
    audit(db, actor, 'read_patient', str(patient_id), patient_id)
    commit(db)
    return result


def grant_access(db, actor, patient_id, account_id, data):
    manager(actor)
    if not repo.patient(db, patient_id, lock=True):
        raise DomainError(404, 'NOT_FOUND', 'Patient not found.')
    account = db.get(CareAccount, account_id)
    if not account or not account.is_active:
        raise DomainError(404, 'NOT_FOUND', 'Active account not found.')
    if account.role in FAMILY and data.is_active and not (data.consent_reference and data.consent_at):
        raise DomainError(422, 'CONSENT_REQUIRED', 'Documented patient consent or legal authorization is required.')
    link = repo.access(db, patient_id, account_id)
    before = serialize(link) if link else None
    if account.role == 'family' and data.is_active:
        other = db.scalar(select(PatientAccess).where(PatientAccess.patient_id == patient_id, PatientAccess.is_family.is_(True), PatientAccess.is_active.is_(True), PatientAccess.account_id != account_id))
        if other:
            raise DomainError(409, 'DESIGNATED_FAMILY_EXISTS', 'Revoke the existing designated family access first.')
    values = data.model_dump()
    if link:
        for key, value in values.items():
            setattr(link, key, value)
    else:
        link = repo.add(db, PatientAccess, patient_id=patient_id, account_id=account_id, is_family=account.role == 'family', **values)
    audit(db, actor, 'access_update', str(account_id), patient_id, before, serialize(link))
    if account.role == 'nurse' and data.is_active and (not before or not before['is_active']):
        notify(db, patient_id, 'nurse_assigned', extra=[f'care:{account_id}'])
    commit(db)
    return serialize(link)


def create_entry(db, actor, patient_id, data):
    authorize(db, actor, patient_id, PERMISSION[data.kind], write=True)
    if actor['role'] not in ('admin', 'nurse', 'therapist') or (actor['role'] == 'therapist' and data.kind != 'physiotherapy'):
        raise DomainError(403, 'FORBIDDEN', 'This role cannot submit this nursing record.')
    old = None
    if data.supersedes_id:
        old = db.scalar(select(CareEntry).where(CareEntry.id == data.supersedes_id).with_for_update())
        if not old or old.patient_id != patient_id or old.kind != data.kind:
            raise DomainError(404, 'NOT_FOUND', 'Original record not found.')
        if db.scalar(select(CareEntry.id).where(CareEntry.supersedes_id == old.id)):
            raise DomainError(409, 'ALREADY_CORRECTED', 'Correct the latest revision instead.')
    if data.kind == 'medication':
        treatment = db.get(CareTreatment, data.data['treatment_id'])
        if not treatment or treatment.patient_id != patient_id:
            raise DomainError(404, 'NOT_FOUND', 'Treatment not found.')
        scheduled = datetime.fromisoformat(data.data['scheduled_at'])
        order = old.data.get('treatment_snapshot', treatment.data) if old else treatment.data
        local = scheduled.astimezone(ZoneInfo(settings.APP_TIMEZONE))
        if not order['start_date'] <= local.date().isoformat() <= order['end_date']:
            raise DomainError(422, 'OUTSIDE_TREATMENT', 'Administration is outside the treatment dates.')
        if local.time().replace(tzinfo=None) not in [time.fromisoformat(value) for value in order['scheduled_times']]:
            raise DomainError(422, 'DOSE_TIME_MISMATCH', 'Use a dose time from the authorized treatment schedule.')
        data.data['treatment_snapshot'] = order
        repo.patient(db, patient_id, lock=True)
        existing = [entry for entry in repo.current_entries(db, patient_id, 'medication') if entry.data['treatment_id'] == treatment.id and datetime.fromisoformat(entry.data['scheduled_at']) == scheduled]
        if existing and (not old or existing[0].id != old.id):
            raise DomainError(409, 'DOSE_EXISTS', 'Correct the existing administration record for this dose.')
        if old and (old.data['treatment_id'] != treatment.id or datetime.fromisoformat(old.data['scheduled_at']) != scheduled):
            raise DomainError(422, 'DOSE_MISMATCH', 'A correction must refer to the same treatment and dose time.')
    if data.kind == 'physiotherapy':
        appointment = db.get(CareAppointment, data.data['appointment_id'])
        if not appointment or appointment.patient_id != patient_id or appointment.kind != 'physiotherapy':
            raise DomainError(404, 'NOT_FOUND', 'Physiotherapy appointment not found.')
        if actor['role'] != 'admin' and appointment.provider_id != actor['id']:
            raise DomainError(403, 'FORBIDDEN', 'Only the assigned therapist may record this session.')
    row = repo.add(db, CareEntry, patient_id=patient_id, kind=data.kind, data=data.data, observed_at=data.observed_at,
                   author=actor['key'], author_name=actor['name'], supersedes_id=data.supersedes_id,
                   correction_reason=data.correction_reason, family_visible=False)
    audit(db, actor, 'correct_entry' if old else 'submit_entry', str(row.id), patient_id,
          serialize(old) if old else None, serialize(row), data.correction_reason)
    if data.kind in ('daily', 'handover', 'physiotherapy'):
        notify(db, patient_id, 'report_submitted', f'report:{row.id}', clinical_only=True)
    if data.kind == 'vital':
        patient = repo.patient(db, patient_id)
        for metric, bounds in patient.monitoring_plan.get('thresholds', {}).items():
            value = data.data.get(metric)
            if value is not None and ((bounds.get('minimum') is not None and value < bounds['minimum']) or (bounds.get('maximum') is not None and value > bounds['maximum'])):
                notify(db, patient_id, 'important_update', f'vital:{row.id}:{metric}')
    commit(db)
    return serialize(row)


def list_entries(db, actor, patient_id, kind, start=None, end=None, search=''):
    authorize(db, actor, patient_id, PERMISSION[kind])
    if actor['role'] in FAMILY and kind in ('vital', 'fluid'):
        raise DomainError(403, 'SUMMARY_ONLY', 'Family accounts may view daily summaries, not raw measurements.')
    rows = repo.current_entries(db, patient_id, kind, start, end, search)
    if actor['role'] in FAMILY:
        rows = [row for row in rows if row.family_visible]
    audit(db, actor, 'read_entries', kind, patient_id)
    commit(db)
    return [serialize(row) for row in rows]


def summary(db, actor, patient_id, start):
    patient = authorize(db, actor, patient_id, 'monitoring')
    if start is None:
        period = patient.monitoring_plan.get('period_start')
        if not period:
            raise DomainError(422, 'REPORTING_START_REQUIRED', 'Choose an explicit reporting start or configure an authorized daily period.')
        local = datetime.now(timezone.utc).astimezone(ZoneInfo(settings.APP_TIMEZONE))
        start = datetime.combine(local.date(), time.fromisoformat(period), tzinfo=local.tzinfo)
        if start > local:
            start -= timedelta(days=1)
        start = start.astimezone(timezone.utc)
    end = start + timedelta(hours=24)
    previous = start - timedelta(hours=24)
    entries = repo.current_entries(db, patient_id, start=previous, end=end)
    current = [row for row in entries if start <= row.observed_at < end]
    fluid = [row for row in current if row.kind == 'fluid']
    intake = sum(row.data['quantity_ml'] for row in fluid if row.data['direction'] == 'intake')
    output = sum(row.data['quantity_ml'] for row in fluid if row.data['direction'] == 'output')
    prior = [row for row in entries if row.kind == 'fluid' and previous <= row.observed_at < start]
    prior_balance = sum(row.data['quantity_ml'] * (1 if row.data['direction'] == 'intake' else -1) for row in prior)
    averages, series = {}, {}
    for metric in ('systolic', 'diastolic', 'heart_rate', 'respiratory_rate', 'temperature', 'spo2', 'glucose', 'pain'):
        values = [{'time': row.observed_at.isoformat(), 'value': row.data[metric]} for row in current if row.kind == 'vital' and row.data.get(metric) is not None]
        averages[metric] = round(sum(item['value'] for item in values) / len(values), 2) if values else None
        if actor['role'] not in FAMILY:
            series[metric] = values
    hours = []
    for hour in range(24):
        low, high = start + timedelta(hours=hour), start + timedelta(hours=hour + 1)
        batch = [row for row in fluid if low <= row.observed_at < high]
        hours.append({'start': low.isoformat(), 'intake_ml': sum(row.data['quantity_ml'] for row in batch if row.data['direction'] == 'intake'), 'output_ml': sum(row.data['quantity_ml'] for row in batch if row.data['direction'] == 'output'), 'entries': len(batch)})
    audit(db, actor, 'read_summary', start.isoformat(), patient_id)
    commit(db)
    return {'start': start.isoformat(), 'end': end.isoformat(), 'averages': averages, 'series': series,
            'intake_ml': intake, 'output_ml': output, 'balance_ml': intake - output, 'previous_balance_ml': prior_balance,
            'hours': hours if actor['role'] not in FAMILY else [], 'monitoring_plan': patient.monitoring_plan if actor['role'] not in FAMILY else {}}


def treatment_schedule(db, actor, patient_id, start):
    authorize(db, actor, patient_id, 'treatments')
    if actor['role'] in FAMILY:
        raise DomainError(403, 'FORBIDDEN', 'Dose administration schedules are for the clinical team.')
    end = start + timedelta(hours=24)
    zone = ZoneInfo(settings.APP_TIMEZONE)
    treatments = db.scalars(select(CareTreatment).where(CareTreatment.patient_id == patient_id)).all()
    recorded = {(row.data['treatment_id'], datetime.fromisoformat(row.data['scheduled_at'])): row for row in repo.current_entries(db, patient_id, 'medication')}
    result = []
    for treatment in treatments:
        day = start.astimezone(zone).date()
        while day <= end.astimezone(zone).date():
            if treatment.data['start_date'] <= day.isoformat() <= treatment.data['end_date']:
                for value in treatment.data['scheduled_times']:
                    scheduled = datetime.combine(day, time.fromisoformat(value), tzinfo=zone).astimezone(timezone.utc)
                    if start <= scheduled < end:
                        entry = recorded.get((treatment.id, scheduled))
                        result.append({'treatment_id': treatment.id, 'medication': treatment.data['medication'], 'dose': treatment.data['dose'], 'scheduled_at': scheduled.isoformat(), 'status': entry.data['status'] if entry else 'pending', 'entry_id': str(entry.id) if entry else None})
            day += timedelta(days=1)
    audit(db, actor, 'read_treatment_schedule', start.isoformat(), patient_id)
    commit(db)
    return sorted(result, key=lambda row: row['scheduled_at'])


def create_shift(db, actor, patient_id, data, shift_id=None):
    manager(actor)
    authorize(db, actor, patient_id, 'roster')
    row = db.get(CareShift, shift_id) if shift_id else None
    if shift_id and (not row or row.patient_id != patient_id):
        raise DomainError(404, 'NOT_FOUND', 'Shift not found.')
    nurse = db.scalar(select(CareAccount).where(CareAccount.id == data.nurse_id).with_for_update())
    link = repo.access(db, patient_id, data.nurse_id)
    cancelling = row is not None and data.cancelled and row.nurse_id == data.nurse_id
    if not nurse or nurse.role != 'nurse' or (not cancelling and (not nurse.is_active or not link or not link.is_active)):
        raise DomainError(422, 'NURSE_ASSIGNMENT_REQUIRED', 'Assign an active nurse to this patient first.')
    starts, ends = data.starts_at, data.starts_at + timedelta(hours=12)
    if not getattr(data, 'cancelled', False):
        conflicts = select(CareShift.id).where(CareShift.nurse_id == nurse.id, CareShift.cancelled.is_(False), CareShift.starts_at < ends, CareShift.ends_at > starts)
        if row:
            conflicts = conflicts.where(CareShift.id != row.id)
        if db.scalar(conflicts):
            raise DomainError(409, 'SHIFT_CONFLICT', 'This nurse already has an overlapping shift.')
    before = serialize(row) if row else None
    old_nurse = row.nurse_id if row else None
    if row:
        row.nurse_id, row.starts_at, row.ends_at, row.cancelled = nurse.id, starts, ends, data.cancelled
    else:
        row = repo.add(db, CareShift, patient_id=patient_id, nurse_id=nurse.id, starts_at=starts, ends_at=ends)
    audit(db, actor, 'roster_update', str(row.id), patient_id, before, serialize(row), getattr(data, 'reason', None))
    notify(db, patient_id, 'roster_changed', extra=[f'care:{value}' for value in {nurse.id, old_nurse} if value])
    commit(db)
    return serialize(row)


def create_appointment(db, actor, patient_id, data):
    authorize(db, actor, patient_id, 'appointments', write=True)
    if actor['role'] not in FAMILY | {'admin'}:
        raise DomainError(403, 'FORBIDDEN', 'Only family, patient or administration may request a visit.')
    row = repo.add(db, CareAppointment, patient_id=patient_id, kind=data.kind, details=data.details.model_dump(mode='json'))
    audit(db, actor, 'new_request', str(row.id), patient_id, after=serialize(row))
    notify(db, patient_id, 'new_request', f'appointment:{row.id}:new')
    commit(db)
    return serialize(row)


def update_appointment(db, actor, patient_id, appointment_id, data):
    manager(actor)
    authorize(db, actor, patient_id, 'appointments')
    row = db.scalar(select(CareAppointment).where(CareAppointment.id == appointment_id, CareAppointment.patient_id == patient_id).with_for_update())
    if not row:
        raise DomainError(404, 'NOT_FOUND', 'Appointment not found.')
    allowed = {'new': {'under_review', 'confirmed', 'cancelled'}, 'under_review': {'under_review', 'confirmed', 'cancelled'}, 'confirmed': {'confirmed', 'completed', 'cancelled'}, 'completed': {'results_uploaded'}, 'results_uploaded': set(), 'cancelled': set()}
    if data.status not in allowed[row.status]:
        raise DomainError(409, 'INVALID_TRANSITION', 'This appointment status change is not permitted.')
    proposed = {**serialize(row), **data.model_dump(exclude_unset=True)}
    if data.status == 'confirmed' and (not proposed['scheduled_at'] or not (proposed['provider_id'] or proposed['facility'])):
        raise DomainError(422, 'APPOINTMENT_REQUIRED', 'A confirmed appointment needs a time and provider or facility.')
    if data.provider_id:
        provider = db.get(CareAccount, data.provider_id)
        link = repo.access(db, patient_id, data.provider_id)
        expected = 'doctor' if row.kind == 'doctor' else 'therapist' if row.kind == 'physiotherapy' else None
        if not provider or not provider.is_active or provider.role not in CLINICAL or (expected and provider.role != expected) or not link or not link.is_active:
            raise DomainError(422, 'PROVIDER_REQUIRED', 'Use an active qualified provider assigned to this patient.')
    if data.status == 'results_uploaded' and not db.scalar(select(CareDocument.id).where(CareDocument.appointment_id == row.id, CareDocument.family_visible.is_(True))):
        raise DomainError(422, 'APPROVED_REPORT_REQUIRED', 'An approved report must be uploaded first.')
    before = serialize(row)
    for key, value in data.model_dump(exclude={'reason'}, exclude_unset=True).items():
        setattr(row, key, value)
    audit(db, actor, 'appointment_update', str(row.id), patient_id, before, serialize(row), data.reason)
    event = 'appointment_cancelled' if row.status == 'cancelled' else 'results_uploaded' if row.status == 'results_uploaded' else 'appointment_confirmed' if row.status == 'confirmed' and before['status'] != 'confirmed' else 'appointment_changed'
    notify(db, patient_id, event, extra=[f'care:{row.provider_id}'] if row.provider_id else [])
    commit(db)
    return serialize(row)
