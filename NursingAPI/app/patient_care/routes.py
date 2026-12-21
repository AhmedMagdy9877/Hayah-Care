import io
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.security import OAuth2PasswordRequestForm
from PIL import Image, UnidentifiedImageError
from pydantic import AwareDatetime
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.models import AdminRole, AdminUser
from app.core.config import settings
from app.core.database import get_db
from app.core.domain_errors import DomainError
from app.core.rate_limit import enforce
from app.core.security import DUMMY_HASH, hash_password, verify_password
from app.patient_care import repository as repo, schemas as s, service as svc
from app.patient_care.dependencies import create_token, current_actor
from app.patient_care.models import CareAccount, CareAppointment, CareAudit, CareDocument, CareEntry, CareNotification, CareShift, CareTreatment, Patient, PatientAccess

router = APIRouter(prefix='/care', tags=['Patient care'])
ACCOUNT_FIELDS = ['id', 'email', 'username', 'full_name', 'role', 'phone', 'is_active', 'created_at']


@router.post('/auth/login')
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    import hashlib
    enforce('rl:care:login:ip:' + (request.client.host if request.client else 'unknown'), settings.LOGIN_RATE_LIMIT, settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
    enforce('rl:care:login:' + hashlib.sha256(form.username.strip().lower().encode()).hexdigest(), settings.LOGIN_RATE_LIMIT, settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
    account = repo.account_by_login(db, form.username)
    valid = verify_password(form.password, account.password_hash if account else DUMMY_HASH)
    if not account or not valid or not account.is_active:
        raise DomainError(401, 'INVALID_CREDENTIALS', 'Incorrect username/email or password.')
    actor = {'key': f'care:{account.id}', 'name': account.full_name}
    svc.audit(db, actor, 'login', str(account.id))
    svc.commit(db)
    return {'access_token': create_token(account), 'token_type': 'bearer'}


@router.post('/auth/staff-login')
def staff_login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    import hashlib
    from app.core.security import create_access_token
    identifier = form.username.strip().lower()
    enforce('rl:care:staff-login:ip:' + (request.client.host if request.client else 'unknown'), settings.LOGIN_RATE_LIMIT, settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
    enforce('rl:care:staff-login:' + hashlib.sha256(identifier.encode()).hexdigest(), settings.LOGIN_RATE_LIMIT, settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)

    # 1. Try AdminUser first
    admin = db.scalar(select(AdminUser).where(func.lower(AdminUser.email) == identifier))
    if admin:
        if not verify_password(form.password, admin.password_hash) or not admin.is_active:
            raise DomainError(401, 'INVALID_CREDENTIALS', 'اسم المستخدم أو كلمة المرور غير صحيحة.')
        token = create_access_token(admin.id, admin.role.value)
        actor = {'key': f'admin:{admin.id}', 'name': admin.full_name}
        svc.audit(db, actor, 'login', str(admin.id))
        svc.commit(db)
        return {'access_token': token, 'token_type': 'bearer', 'portal': 'admin'}

    # 2. Otherwise try CareAccount (staff roles only: nurse, doctor, therapist)
    account = repo.account_by_login(db, identifier)
    valid = verify_password(form.password, account.password_hash if account else DUMMY_HASH)
    if not account or not valid or not account.is_active:
        raise DomainError(401, 'INVALID_CREDENTIALS', 'اسم المستخدم أو كلمة المرور غير صحيحة.')
    if account.role not in ('nurse', 'doctor', 'therapist'):
        raise DomainError(403, 'USE_FAMILY_PORTAL', 'هذا الحساب خاص بالمريض/الأسرة. يرجى الدخول من بوابة المريض والأسرة.')
    actor = {'key': f'care:{account.id}', 'name': account.full_name}
    svc.audit(db, actor, 'login', str(account.id))
    svc.commit(db)
    return {'access_token': create_token(account), 'token_type': 'bearer', 'portal': 'nurse'}


@router.post('/auth/register', status_code=201)
def register_family(request: Request, data: s.FamilyRegister, db: Session = Depends(get_db)):
    enforce('rl:care:register:ip:' + (request.client.host if request.client else 'unknown'), 10, 3600)
    uname = data.username.lower() if data.username else None
    email = data.email.lower() if data.email else f'{uname}@users.amancare.local'
    if uname and repo.account_by_username(db, uname):
        raise DomainError(409, 'USERNAME_EXISTS', 'اسم المستخدم مسجل بالفعل. اختر اسمًا آخر أو سجّل الدخول.')
    if repo.account_by_email(db, email):
        raise DomainError(409, 'EMAIL_EXISTS', 'البريد الإلكتروني مسجل بالفعل. يمكنك تسجيل الدخول مباشرة.')
    account = CareAccount(
        username=uname,
        email=email,
        full_name=data.full_name,
        role='family',
        phone=data.phone,
        password_hash=hash_password(data.password),
        is_active=True,
    )
    db.add(account)
    db.flush()
    actor = {'key': f'care:{account.id}', 'name': account.full_name}
    svc.audit(db, actor, 'self_register', str(account.id), after={'username': uname, 'role': 'family'})
    svc.commit(db)
    return {
        'access_token': create_token(account),
        'token_type': 'bearer',
        'user': {'id': account.id, 'username': account.username, 'email': account.email, 'full_name': account.full_name, 'role': 'family'},
    }


@router.get('/notification-settings')
def notification_settings(actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    from app.patient_care.notifications import configuration
    svc.manager(actor)
    result = configuration(actor['id'])
    result['can_configure'] = db.get(AdminUser, actor['id']).role == AdminRole.owner
    return result


@router.put('/notification-settings')
def configure_notifications(data: s.NotificationSetup, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    from app.patient_care.notifications import save_configuration
    svc.manager(actor)
    if db.get(AdminUser, actor['id']).role != AdminRole.owner:
        raise DomainError(403, 'OWNER_REQUIRED', 'Only the owner may configure messaging credentials.')
    save_configuration(data, actor['id'])
    for channel in ('sms', 'whatsapp'):
        column = getattr(CareNotification, channel + '_status')
        for row in db.scalars(select(CareNotification).where(CareNotification.recipient == actor['key'], column == 'missing_phone')):
            setattr(row, channel + '_status', 'pending')
    svc.audit(db, actor, 'configure_notifications', 'notification_settings', after={'provider': data.provider, 'admin_phone_configured': bool(data.admin_phone)})
    svc.commit(db)
    return notification_settings(actor, db)


@router.post('/notification-settings/test')
def test_notification(data: s.NotificationTest, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    from app.patient_care.notifications import configuration, generic_message
    from app.service_requests.notifications import _send_sms
    svc.manager(actor)
    if db.get(AdminUser, actor['id']).role != AdminRole.owner:
        raise DomainError(403, 'OWNER_REQUIRED', 'Only the owner may send a configuration test.')
    enforce(f"rl:care:sms-test:{actor['id']}", 3, 3600)
    if not configuration()['sms_configured']:
        raise DomainError(422, 'SMS_NOT_CONFIGURED', 'Save valid provider credentials and an SMS-enabled sender before testing.')
    accepted, outcome = _send_sms(data.phone, generic_message())
    status = 'accepted' if accepted else 'rejected' if outcome == 'PROVIDER_REJECTED' else 'rate_limited' if outcome == 'RATE_LIMITED' else 'unknown'
    svc.audit(db, actor, 'test_sms', 'notification_settings', after={'status': status})
    svc.commit(db)
    return {'status': status, 'provider_accepted': accepted, 'delivery_confirmed': False}


@router.get('/me')
def me(actor: dict = Depends(current_actor)):
    return actor


@router.post('/auth/change-password', status_code=204)
def change_password(data: s.PasswordChange, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    if actor['role'] == 'admin':
        raise DomainError(403, 'ADMIN_PASSWORD', 'Use the existing administration password screen.')
    enforce(f"rl:care:password:{actor['id']}", 5, 900)
    account = db.get(CareAccount, actor['id'])
    if not verify_password(data.current_password, account.password_hash):
        raise DomainError(400, 'WRONG_PASSWORD', 'Current password is incorrect.')
    if data.current_password == data.new_password:
        raise DomainError(422, 'SAME_PASSWORD', 'Choose a different password.')
    account.password_hash = hash_password(data.new_password)
    account.token_version += 1
    svc.audit(db, actor, 'change_password', str(account.id))
    svc.commit(db)
    return Response(status_code=204)


@router.get('/dashboard')
def care_dashboard(actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    patients = svc.list_patients(db, actor)
    if actor['role'] == 'admin':
        allowed = {name: [row['id'] for row in patients] for name in ('reports', 'roster', 'appointments')}
    else:
        links = db.scalars(select(PatientAccess).where(PatientAccess.account_id == actor['id'], PatientAccess.is_active.is_(True))).all()
        allowed = {name: [row.patient_id for row in links if name in row.permissions] for name in ('reports', 'roster', 'appointments')}
    current = select(CareEntry.supersedes_id).where(CareEntry.supersedes_id.is_not(None))
    report_query = select(CareEntry).where(CareEntry.patient_id.in_(allowed['reports']), CareEntry.kind.in_(['daily', 'handover', 'physiotherapy']), CareEntry.id.not_in(current))
    if actor['role'] in svc.FAMILY:
        report_query = report_query.where(CareEntry.family_visible.is_(True))
    if actor['role'] == 'admin':
        report_query = report_query.where(CareEntry.family_visible.is_(False))
    reports = db.scalars(report_query.order_by(CareEntry.created_at.desc()).limit(20)).all()
    shift_query = select(CareShift).where(CareShift.patient_id.in_(allowed['roster']), CareShift.cancelled.is_(False), CareShift.ends_at >= datetime.now(timezone.utc))
    if actor['role'] == 'nurse':
        shift_query = shift_query.where(CareShift.nurse_id == actor['id'])
    shifts = db.scalars(shift_query.order_by(CareShift.starts_at).limit(20)).all()
    appointments = db.scalars(select(CareAppointment).where(CareAppointment.patient_id.in_(allowed['appointments'])).order_by(CareAppointment.created_at.desc()).limit(20)).all()
    svc.audit(db, actor, 'read_dashboard', 'dashboard')
    svc.commit(db)
    return {'patients': patients,
            'reports': [svc.serialize(row, ['id', 'patient_id', 'kind', 'author_name', 'observed_at', 'family_visible']) for row in reports],
            'shifts': [{**svc.serialize(row), 'nurse_name': db.get(CareAccount, row.nurse_id).full_name} for row in shifts],
            'appointments': [svc.serialize(row, ['id', 'patient_id', 'kind', 'status', 'scheduled_at']) for row in appointments]}


@router.get('/overview')
def overview(actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    result = {'patients': db.scalar(select(func.count()).select_from(Patient)),
              'active_accounts': db.scalar(select(func.count()).select_from(CareAccount).where(CareAccount.is_active.is_(True))),
              'appointments': {status: total for status, total in db.execute(select(CareAppointment.status, func.count()).group_by(CareAppointment.status))},
              'reports_waiting_approval': db.scalar(select(func.count()).select_from(CareEntry).where(CareEntry.kind.in_(['daily', 'handover', 'physiotherapy']), CareEntry.family_visible.is_(False), CareEntry.id.not_in(select(CareEntry.supersedes_id).where(CareEntry.supersedes_id.is_not(None)))))}
    svc.audit(db, actor, 'read_overview', 'overview')
    svc.commit(db)
    return result


@router.get('/accounts')
def accounts(actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    rows = db.scalars(select(CareAccount).order_by(CareAccount.full_name)).all()
    svc.audit(db, actor, 'read_accounts', 'accounts')
    svc.commit(db)
    return [svc.serialize(row, ACCOUNT_FIELDS) for row in rows]


@router.post('/accounts', status_code=201)
def create_account(data: s.AccountCreate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.serialize(svc.create_account(db, actor, data), ACCOUNT_FIELDS)


@router.patch('/accounts/{account_id}')
def update_account(account_id: int, data: s.AccountUpdate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    row = db.get(CareAccount, account_id)
    if not row:
        raise DomainError(404, 'NOT_FOUND', 'Account not found.')
    before = svc.serialize(row, ['is_active', 'full_name', 'username', 'phone'])
    if 'username' in data.model_fields_set and data.username:
        other = repo.account_by_username(db, data.username)
        if other and other.id != row.id:
            raise DomainError(409, 'USERNAME_EXISTS', 'This username already exists.')
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(row, name, value)
    if 'is_active' in data.model_fields_set:
        row.token_version += 1
    if 'phone' in data.model_fields_set:
        for channel in ('sms', 'whatsapp'):
            column = getattr(CareNotification, channel + '_status')
            for notification in db.scalars(select(CareNotification).where(CareNotification.recipient == f'care:{account_id}', column == 'missing_phone')):
                setattr(notification, channel + '_status', 'pending')
    svc.audit(db, actor, 'account_update', str(account_id), before=before, after=svc.serialize(row, ['is_active', 'full_name', 'username', 'phone']))
    svc.commit(db)
    return svc.serialize(row, ACCOUNT_FIELDS)


@router.post('/accounts/{account_id}/reset-password', status_code=204)
def reset_password(account_id: int, data: s.PasswordReset, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    row = db.get(CareAccount, account_id)
    if not row:
        raise DomainError(404, 'NOT_FOUND', 'Account not found.')
    row.password_hash = hash_password(data.password)
    row.token_version += 1
    svc.audit(db, actor, 'recover_account', str(account_id), reason=data.reason)
    svc.commit(db)
    return Response(status_code=204)


@router.get('/patients')
def patients(search: str = Query(default='', max_length=100), actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.list_patients(db, actor, search)


@router.post('/patients', status_code=201)
def create_patient(data: s.PatientCreate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    row = repo.add(db, Patient, **data.model_dump(mode='json'))
    svc.audit(db, actor, 'create_patient', str(row.id), row.id, after=svc.serialize(row))
    svc.commit(db)
    return svc.serialize(row)


@router.get('/patients/{patient_id}')
def patient(patient_id: int, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.patient_detail(db, actor, patient_id)


@router.put('/patients/{patient_id}')
def update_patient(patient_id: int, data: s.PatientCreate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    row = svc.authorize(db, actor, patient_id, 'profile')
    before = svc.serialize(row)
    for key, value in data.model_dump(mode='json').items():
        setattr(row, key, value)
    svc.audit(db, actor, 'update_patient', str(row.id), row.id, before, svc.serialize(row))
    svc.notify(db, patient_id, 'important_update')
    svc.commit(db)
    return svc.serialize(row)


@router.put('/patients/{patient_id}/diagnosis')
def diagnosis(patient_id: int, data: s.Diagnosis, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    row = svc.authorize(db, actor, patient_id, 'profile', write=True)
    if actor['role'] not in ('admin', 'doctor'):
        raise DomainError(403, 'FORBIDDEN', 'Only the medical administration or assigned doctor may record approved diagnoses.')
    if actor['role'] == 'doctor' and data.approved_by != actor['name']:
        raise DomainError(422, 'APPROVER_MISMATCH', 'Doctors approve diagnoses under their own name.')
    before = {'diagnosis': row.diagnosis, 'approved_by': row.diagnosis_approved_by, 'approved_at': row.diagnosis_approved_at}
    row.diagnosis, row.diagnosis_approved_by, row.diagnosis_approved_at = data.diagnosis, data.approved_by, data.approved_at
    svc.audit(db, actor, 'approved_diagnosis', str(row.id), row.id, before, {'diagnosis': row.diagnosis, 'approved_by': row.diagnosis_approved_by, 'approved_at': row.diagnosis_approved_at}, data.reason)
    svc.notify(db, patient_id, 'profile_updated')
    svc.commit(db)
    return {'diagnosis': row.diagnosis, 'approved_by': row.diagnosis_approved_by, 'approved_at': row.diagnosis_approved_at}


@router.get('/patients/{patient_id}/permissions')
def permissions(patient_id: int, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    if actor['role'] == 'admin':
        svc.authorize(db, actor, patient_id, 'profile')
        result = ['profile', 'treatments', 'monitoring', 'reports', 'roster', 'appointments', 'documents']
    else:
        link = repo.access(db, patient_id, actor['id'])
        if not link or not link.is_active:
            raise DomainError(404, 'NOT_FOUND', 'Patient not found.')
        result = link.permissions
    svc.audit(db, actor, 'read_permissions', 'permissions', patient_id)
    svc.commit(db)
    return result


@router.get('/patients/{patient_id}/access')
def access_list(patient_id: int, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    svc.authorize(db, actor, patient_id, 'profile')
    rows = db.scalars(select(PatientAccess).where(PatientAccess.patient_id == patient_id)).all()
    svc.audit(db, actor, 'read_access', 'access', patient_id)
    svc.commit(db)
    return [svc.serialize(row) for row in rows]


@router.put('/patients/{patient_id}/access/{account_id}')
def grant(patient_id: int, account_id: int, data: s.AccessGrant, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.grant_access(db, actor, patient_id, account_id, data)


@router.get('/patients/{patient_id}/treatments')
def treatments(patient_id: int, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.authorize(db, actor, patient_id, 'treatments')
    query = select(CareTreatment).where(CareTreatment.patient_id == patient_id).order_by(CareTreatment.id)
    if actor['role'] in svc.FAMILY:
        today = datetime.now(timezone.utc).astimezone(ZoneInfo(settings.APP_TIMEZONE)).date().isoformat()
        query = query.where(CareTreatment.data['start_date'].as_string() <= today, CareTreatment.data['end_date'].as_string() >= today)
    rows = db.scalars(query).all()
    svc.audit(db, actor, 'read_treatments', 'treatments', patient_id)
    svc.commit(db)
    return [svc.serialize(row) for row in rows]


@router.get('/patients/{patient_id}/treatment-schedule')
def treatment_schedule(patient_id: int, start: AwareDatetime, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.treatment_schedule(db, actor, patient_id, start)


@router.post('/patients/{patient_id}/treatments', status_code=201)
def create_treatment(patient_id: int, data: s.Treatment, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    svc.authorize(db, actor, patient_id, 'treatments')
    row = repo.add(db, CareTreatment, patient_id=patient_id, data=data.model_dump(mode='json'))
    svc.audit(db, actor, 'authorized_treatment', str(row.id), patient_id, after=svc.serialize(row))
    svc.notify(db, patient_id, 'treatment_changed')
    svc.commit(db)
    return svc.serialize(row)


@router.put('/patients/{patient_id}/treatments/{treatment_id}')
def update_treatment(patient_id: int, treatment_id: int, data: s.Treatment, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    svc.authorize(db, actor, patient_id, 'treatments')
    row = db.get(CareTreatment, treatment_id)
    if not row or row.patient_id != patient_id:
        raise DomainError(404, 'NOT_FOUND', 'Treatment not found.')
    before = svc.serialize(row)
    row.data = data.model_dump(mode='json')
    svc.audit(db, actor, 'authorized_treatment_change', str(row.id), patient_id, before, svc.serialize(row), data.authorization_reference)
    svc.notify(db, patient_id, 'treatment_changed')
    svc.commit(db)
    return svc.serialize(row)


@router.post('/patients/{patient_id}/entries', status_code=201)
def create_entry(patient_id: int, data: s.EntryCreate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    enforce(f"rl:care:entries:{actor['key']}", 120, 60)
    return svc.create_entry(db, actor, patient_id, data)


@router.get('/patients/{patient_id}/entries')
def entries(patient_id: int, kind: str = Query(pattern='^(daily|handover|vital|fluid|medication|physiotherapy)$'), start: AwareDatetime | None = None, end: AwareDatetime | None = None, search: str = Query(default='', max_length=100), actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    if start and end and start >= end:
        raise DomainError(422, 'INVALID_PERIOD', 'Reporting end must be after the start.')
    return svc.list_entries(db, actor, patient_id, kind, start, end, search)


@router.patch('/patients/{patient_id}/entries/{entry_id}/sharing')
def share_entry(patient_id: int, entry_id: UUID, data: s.ShareUpdate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    svc.authorize(db, actor, patient_id, 'reports')
    row = db.get(CareEntry, entry_id)
    if not row or row.patient_id != patient_id:
        raise DomainError(404, 'NOT_FOUND', 'Entry not found.')
    if row.kind in ('vital', 'fluid'):
        raise DomainError(422, 'SUMMARY_ONLY', 'Raw measurements are not shared; daily summaries are available.')
    before = {'family_visible': row.family_visible}
    row.family_visible = data.family_visible
    svc.audit(db, actor, 'authorize_report', str(row.id), patient_id, before, {'family_visible': row.family_visible}, data.reason)
    if data.family_visible:
        svc.notify(db, patient_id, 'daily_report' if row.kind == 'daily' else 'handover_report' if row.kind == 'handover' else 'therapy_report', f'share:{row.id}:{uuid4()}')
    svc.commit(db)
    return svc.serialize(row)


@router.get('/patients/{patient_id}/summary')
def summary(patient_id: int, start: datetime | None = None, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    if start is not None and start.tzinfo is None:
        raise DomainError(422, 'TIMEZONE_REQUIRED', 'Use a timezone-aware reporting start time.')
    return svc.summary(db, actor, patient_id, start)


@router.get('/patients/{patient_id}/shifts')
def shifts(patient_id: int, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.authorize(db, actor, patient_id, 'roster')
    rows = db.scalars(select(CareShift).where(CareShift.patient_id == patient_id).order_by(CareShift.starts_at)).all()
    result = []
    for row in rows:
        item = svc.serialize(row)
        item['nurse_name'] = db.get(CareAccount, row.nurse_id).full_name
        result.append(item)
    svc.audit(db, actor, 'read_roster', 'shifts', patient_id)
    svc.commit(db)
    return result


@router.post('/patients/{patient_id}/shifts', status_code=201)
def create_shift(patient_id: int, data: s.ShiftCreate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.create_shift(db, actor, patient_id, data)


@router.put('/patients/{patient_id}/shifts/{shift_id}')
def update_shift(patient_id: int, shift_id: int, data: s.ShiftUpdate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.create_shift(db, actor, patient_id, data, shift_id)


@router.post('/patients/{patient_id}/shifts/{shift_id}/attendance')
def attendance(patient_id: int, shift_id: int, data: s.Attendance, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.authorize(db, actor, patient_id, 'roster', write=True)
    row = db.scalar(select(CareShift).where(CareShift.id == shift_id, CareShift.patient_id == patient_id).with_for_update())
    if not row or row.cancelled:
        raise DomainError(404, 'NOT_FOUND', 'Active shift not found.')
    if actor['role'] != 'nurse' or row.nurse_id != actor['id']:
        raise DomainError(403, 'FORBIDDEN', 'Only the assigned nurse may record attendance.')
    field = 'arrived_at' if data.event == 'arrival' else 'departed_at'
    if getattr(row, field) or (data.event == 'departure' and not row.arrived_at):
        raise DomainError(409, 'ATTENDANCE_ORDER', 'Attendance is already recorded or arrival is missing.')
    setattr(row, field, datetime.now(timezone.utc))
    svc.audit(db, actor, 'attendance', str(row.id), patient_id, after={field: getattr(row, field)})
    svc.commit(db)
    return svc.serialize(row)


@router.get('/patients/{patient_id}/appointments')
def appointments(patient_id: int, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.authorize(db, actor, patient_id, 'appointments')
    rows = db.scalars(select(CareAppointment).where(CareAppointment.patient_id == patient_id).order_by(CareAppointment.created_at.desc())).all()
    svc.audit(db, actor, 'read_appointments', 'appointments', patient_id)
    svc.commit(db)
    return [svc.serialize(row) for row in rows]


@router.post('/patients/{patient_id}/appointments', status_code=201)
def create_appointment(patient_id: int, data: s.AppointmentCreate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.create_appointment(db, actor, patient_id, data)


@router.put('/patients/{patient_id}/appointments/{appointment_id}')
def update_appointment(patient_id: int, appointment_id: int, data: s.AppointmentUpdate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    return svc.update_appointment(db, actor, patient_id, appointment_id, data)


@router.get('/patients/{patient_id}/documents')
def documents(patient_id: int, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.authorize(db, actor, patient_id, 'documents')
    query = select(CareDocument).where(CareDocument.patient_id == patient_id)
    if actor['role'] in svc.FAMILY:
        query = query.where(CareDocument.family_visible.is_(True))
    rows = db.scalars(query.order_by(CareDocument.created_at.desc())).all()
    svc.audit(db, actor, 'read_documents', 'documents', patient_id)
    svc.commit(db)
    return [svc.serialize(row) for row in rows]


@router.post('/patients/{patient_id}/documents', status_code=201)
def upload(patient_id: int, file: UploadFile = File(), consent_reference: str = Form(min_length=1, max_length=500), appointment_id: int | None = Form(default=None), actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.authorize(db, actor, patient_id, 'documents', write=actor['role'] not in svc.FAMILY)
    consent_reference = consent_reference.strip()
    if not consent_reference:
        raise DomainError(422, 'CONSENT_REQUIRED', 'Documented consent is required for this upload.')
    if appointment_id:
        appointment = db.get(CareAppointment, appointment_id)
        if not appointment or appointment.patient_id != patient_id:
            raise DomainError(404, 'NOT_FOUND', 'Appointment not found.')
    raw = file.file.read(settings.CARE_UPLOAD_MAX_BYTES + 1)
    if len(raw) > settings.CARE_UPLOAD_MAX_BYTES:
        raise DomainError(413, 'FILE_TOO_LARGE', 'File exceeds the upload limit.')
    if raw.startswith(b'%PDF-'):
        content_type, extension = 'application/pdf', '.pdf'
    else:
        try:
            image = Image.open(io.BytesIO(raw))
            if image.format not in ('JPEG', 'PNG') or image.width * image.height > 20000000:
                raise ValueError('Unsupported image')
            image.load()
            output = io.BytesIO()
            image.convert('RGB').save(output, format='JPEG', quality=90)
            raw = output.getvalue()
            content_type, extension = 'image/jpeg', '.jpg'
        except (UnidentifiedImageError, ValueError, OSError, Image.DecompressionBombError) as exc:
            raise DomainError(422, 'UNSUPPORTED_FILE', 'Upload a valid PDF, JPEG or PNG file.') from exc
    if len(raw) > settings.CARE_UPLOAD_MAX_BYTES:
        raise DomainError(413, 'FILE_TOO_LARGE', 'Re-encoded image exceeds the upload limit.')
    document_id = uuid4()
    root = Path(settings.CARE_UPLOAD_DIR).resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = root / f'{document_id}{extension}'
    try:
        with path.open('xb') as stream:
            stream.write(raw)
        filename = (file.filename or 'report').replace('\\', '/').split('/')[-1]
        filename = ''.join(char for char in filename if char.isprintable())[:150] or 'report'
        row = repo.add(db, CareDocument, id=document_id, patient_id=patient_id, appointment_id=appointment_id,
                       filename=filename, content_type=content_type, byte_size=len(raw), consent_reference=consent_reference)
        svc.audit(db, actor, 'upload_document', str(row.id), patient_id, after=svc.serialize(row))
        svc.commit(db)
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    return svc.serialize(row)


@router.patch('/patients/{patient_id}/documents/{document_id}/sharing')
def share_document(patient_id: int, document_id: UUID, data: s.ShareUpdate, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    svc.authorize(db, actor, patient_id, 'documents')
    row = db.get(CareDocument, document_id)
    if not row or row.patient_id != patient_id:
        raise DomainError(404, 'NOT_FOUND', 'Document not found.')
    before = {'family_visible': row.family_visible}
    row.family_visible = data.family_visible
    svc.audit(db, actor, 'authorize_document', str(row.id), patient_id, before, {'family_visible': row.family_visible}, data.reason)
    if data.family_visible:
        svc.notify(db, patient_id, 'results_uploaded', f'document:{row.id}:{uuid4()}')
    svc.commit(db)
    return svc.serialize(row)


@router.get('/patients/{patient_id}/documents/{document_id}/download')
def download(patient_id: int, document_id: UUID, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.authorize(db, actor, patient_id, 'documents')
    row = db.get(CareDocument, document_id)
    if not row or row.patient_id != patient_id or (actor['role'] in svc.FAMILY and not row.family_visible):
        raise DomainError(404, 'NOT_FOUND', 'Document not found.')
    extension = '.pdf' if row.content_type == 'application/pdf' else '.jpg'
    path = Path(settings.CARE_UPLOAD_DIR).resolve() / f'{row.id}{extension}'
    if not path.is_file():
        raise DomainError(404, 'NOT_FOUND', 'Document storage is unavailable.')
    svc.audit(db, actor, 'download_document', str(row.id), patient_id)
    svc.commit(db)
    return FileResponse(path, media_type=row.content_type, filename=row.filename, headers={'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'no-store', 'Content-Security-Policy': "sandbox; default-src 'none'"})


@router.get('/patients/{patient_id}/audit')
def audit_log(patient_id: int, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    svc.manager(actor)
    svc.authorize(db, actor, patient_id, 'profile')
    rows = db.scalars(select(CareAudit).where(CareAudit.patient_id == patient_id).order_by(CareAudit.id.desc()).limit(500)).all()
    svc.audit(db, actor, 'read_audit', 'audit', patient_id)
    svc.commit(db)
    return [svc.serialize(row) for row in rows]


@router.get('/notifications')
def notifications(actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    query = select(CareNotification).where(CareNotification.recipient == actor['key'])
    if actor['role'] != 'admin':
        permitted = select(PatientAccess.patient_id).where(PatientAccess.account_id == actor['id'], PatientAccess.is_active.is_(True))
        query = query.where(CareNotification.patient_id.in_(permitted))
    rows = [row for row in db.scalars(query.order_by(CareNotification.created_at.desc()).limit(100)) if svc.notification_visible(db, actor, row)]
    svc.audit(db, actor, 'read_notifications', 'notifications')
    svc.commit(db)
    return [svc.serialize(row, ['id', 'patient_id', 'event', 'read_at', 'sms_status', 'whatsapp_status', 'created_at']) for row in rows]


@router.post('/notifications/{notification_id}/read', status_code=204)
def read_notification(notification_id: UUID, actor: dict = Depends(current_actor), db: Session = Depends(get_db)):
    row = db.get(CareNotification, notification_id)
    if not row or row.recipient != actor['key']:
        raise DomainError(404, 'NOT_FOUND', 'Notification not found.')
    if not svc.notification_visible(db, actor, row):
        raise DomainError(404, 'NOT_FOUND', 'Notification not found.')
    row.read_at = datetime.now(timezone.utc)
    svc.audit(db, actor, 'read_notification', str(row.id), row.patient_id)
    svc.commit(db)
    return Response(status_code=204)
