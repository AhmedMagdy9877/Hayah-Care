import asyncio
import base64
import json
import logging
import os
from pathlib import Path
from threading import Lock
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select

from app.auth.models import AdminRole, AdminUser
from app.core.config import Settings, settings
from app.core.domain_errors import DomainError
from app.core.database import SessionLocal
from app.core.rate_limit import hit
from app.patient_care import repository as repo, service as svc
from app.patient_care.models import CareAccount, CareAppointment, CareNotification, Patient, PatientAccess
from app.service_requests.notifications import _send_sms, _to_e164_eg

logger = logging.getLogger(__name__)
RETRYABLE = ('pending', 'not_configured', 'rate_limited')
configuration_lock = Lock()


def save_configuration(data, actor_id):
    with configuration_lock:
        target = Path(settings.CARE_NOTIFICATION_CONFIG_FILE).resolve()
        if target == Path('.env').resolve():
            raise DomainError(422, 'PRIVATE_CONFIG_REQUIRED', 'Use a separate private messaging configuration file.')
        names = {'SMS_PROVIDER', 'TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN', 'TWILIO_FROM_NUMBER', 'CARE_ADMIN_SMS_PHONES', 'CARE_VISIT_REMINDER_MINUTES'}
        stored = json.loads(target.read_text(encoding='utf-8')) if target.exists() else {}
        values = {name: value for name, value in stored.items() if name in names}
        values['SMS_PROVIDER'] = data.provider
        for name, value in [('TWILIO_ACCOUNT_SID', data.account_sid), ('TWILIO_AUTH_TOKEN', data.auth_token), ('TWILIO_FROM_NUMBER', data.from_number)]:
            if value is not None:
                values[name] = value.get_secret_value() if hasattr(value, 'get_secret_value') else value
        if 'admin_phone' in data.model_fields_set:
            phones = dict(values.get('CARE_ADMIN_SMS_PHONES', settings.CARE_ADMIN_SMS_PHONES))
            phones[str(actor_id)] = _to_e164_eg(data.admin_phone) if data.admin_phone else ''
            values['CARE_ADMIN_SMS_PHONES'] = phones
        if 'visit_reminder_minutes' in data.model_fields_set:
            values['CARE_VISIT_REMINDER_MINUTES'] = data.visit_reminder_minutes
        current = Settings()
        checked = Settings(**{**values, **{name: getattr(current, name) for name in names if name in os.environ}})
        if checked.SMS_PROVIDER != data.provider:
            raise DomainError(422, 'SERVER_MANAGED_PROVIDER', 'The SMS provider is controlled by the server environment.')
        if data.provider == 'twilio' and not all((checked.TWILIO_ACCOUNT_SID, checked.TWILIO_AUTH_TOKEN, checked.TWILIO_FROM_NUMBER)):
            raise DomainError(422, 'SMS_CONFIG_INCOMPLETE', 'Enter the Twilio account SID, authentication token and SMS-enabled sender number.')
        if data.provider == 'webhook' and not checked.SMS_WEBHOOK_URL:
            raise DomainError(422, 'GATEWAY_NOT_CONFIGURED', 'Configure the approved gateway URL privately on the server first.')
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix('.tmp')
        temporary.write_text(json.dumps(values, ensure_ascii=False), encoding='utf-8')
        os.replace(temporary, target)
        for name in values:
            setattr(settings, name, getattr(checked, name))


def configuration(actor_id=None):
    sms = bool(settings.SMS_PROVIDER == 'twilio' and settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER) or bool(settings.SMS_PROVIDER == 'webhook' and settings.SMS_WEBHOOK_URL)
    whatsapp = all((settings.WHATSAPP_ACCOUNT_SID, settings.WHATSAPP_AUTH_TOKEN, settings.WHATSAPP_FROM_NUMBER, settings.WHATSAPP_CONTENT_SID))
    return {'worker_enabled': settings.CARE_NOTIFICATION_WORKER_ENABLED, 'sms_configured': sms, 'whatsapp_configured': whatsapp, 'visit_reminder_minutes': settings.CARE_VISIT_REMINDER_MINUTES, 'provider': settings.SMS_PROVIDER, 'sender_configured': bool(settings.TWILIO_FROM_NUMBER), 'credentials_configured': bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN), 'admin_phone': settings.CARE_ADMIN_SMS_PHONES.get(str(actor_id), '') if actor_id is not None else ''}


def generic_message():
    return 'أمان كير (Aman Care): يوجد إشعار جديد في حسابك. سجّل الدخول إلى بوابة أمان كير الآمنة للاطلاع على التفاصيل.'


def send_whatsapp(phone):
    if not configuration()['whatsapp_configured']:
        return 'not_configured'
    phone = _to_e164_eg(phone)
    if not phone:
        return 'missing_phone'
    allowed, _ = hit('rl:care:whatsapp:hour', settings.SMS_MAX_PER_HOUR, 3600)
    recipient_allowed, _ = hit('rl:care:whatsapp:recipient:' + phone, 6, 3600)
    if not allowed or not recipient_allowed:
        return 'rate_limited'
    data = urllib.parse.urlencode({'To': 'whatsapp:' + phone, 'From': settings.WHATSAPP_FROM_NUMBER, 'ContentSid': settings.WHATSAPP_CONTENT_SID}).encode()
    credentials = base64.b64encode(f'{settings.WHATSAPP_ACCOUNT_SID}:{settings.WHATSAPP_AUTH_TOKEN}'.encode()).decode()
    request = urllib.request.Request(f'https://api.twilio.com/2010-04-01/Accounts/{settings.WHATSAPP_ACCOUNT_SID}/Messages.json', data=data, headers={'Authorization': 'Basic ' + credentials, 'Content-Type': 'application/x-www-form-urlencoded'}, method='POST')
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read())
        if not result.get('sid') or result.get('error_code') or result.get('status') not in ('accepted', 'queued', 'sending', 'sent', 'delivered'):
            return 'rejected'
        return 'accepted'
    except Exception as exc:
        logger.warning('WhatsApp submission outcome unknown (%s)', type(exc).__name__)
        return 'unknown'


def recipient(db, row):
    kind, account_id = row.recipient.split(':')
    if kind == 'admin':
        account = db.get(AdminUser, int(account_id))
        return bool(account and account.is_active and account.role in (AdminRole.owner, AdminRole.admin)), settings.CARE_ADMIN_SMS_PHONES.get(account_id)
    account = db.scalar(select(CareAccount).where(CareAccount.id == int(account_id)).with_for_update().execution_options(populate_existing=True))
    link = db.scalar(select(PatientAccess).where(PatientAccess.patient_id == row.patient_id, PatientAccess.account_id == int(account_id)).with_for_update().execution_options(populate_existing=True))
    valid = bool(account and account.is_active and link and link.is_active and svc.notification_permission(row.event) in link.permissions)
    return valid, account.phone if account else None


def deliver(db, notification_id, channel):
    field = channel + '_status'
    row = db.scalar(select(CareNotification).where(CareNotification.id == notification_id).with_for_update(skip_locked=True))
    if not row or getattr(row, field) not in RETRYABLE:
        db.commit()
        return
    valid, phone = recipient(db, row)
    if not valid:
        setattr(row, field, 'revoked')
        db.commit()
        return
    if not configuration()[channel + '_configured']:
        setattr(row, field, 'not_configured')
        db.commit()
        return
    if not phone:
        setattr(row, field, 'missing_phone')
        db.commit()
        return
    setattr(row, field, 'unknown')
    db.commit()
    # An uncertain submission is never retried automatically, avoiding duplicate messages.
    row = db.scalar(select(CareNotification).where(CareNotification.id == notification_id).with_for_update())
    valid, phone = recipient(db, row)
    if not valid:
        status = 'revoked'
    elif channel == 'whatsapp':
        status = send_whatsapp(phone)
    else:
        accepted, result = _send_sms(phone, generic_message())
        status = 'accepted' if accepted else 'rate_limited' if result == 'RATE_LIMITED' else 'not_configured' if result in ('NOT_CONFIGURED', 'INCOMPLETE_CONFIG') else 'rejected' if result == 'PROVIDER_REJECTED' else 'missing_phone' if result in ('MISSING_PHONE', 'INVALID_PHONE') else 'unknown'
    setattr(row, field, status)
    db.commit()


def generate_reminders(db, now):
    lead = settings.CARE_VISIT_REMINDER_MINUTES
    if lead:
        visits = db.scalars(select(CareAppointment).where(CareAppointment.status == 'confirmed', CareAppointment.scheduled_at > now, CareAppointment.scheduled_at <= now + timedelta(minutes=lead))).all()
        for visit in visits:
            svc.notify(db, visit.patient_id, 'upcoming_visit', f'visit:{visit.id}:{visit.scheduled_at.isoformat()}', extra=[f'care:{visit.provider_id}'] if visit.provider_id else [])
    for patient in db.scalars(select(Patient).where(Patient.monitoring_plan['interval_minutes'].as_integer() > 0)):
        interval = patient.monitoring_plan['interval_minutes']
        vitals = repo.current_entries(db, patient.id, 'vital')
        latest = max(vitals, key=lambda row: row.observed_at) if vitals else None
        if latest and now >= latest.observed_at + timedelta(minutes=interval):
            svc.notify(db, patient.id, 'monitoring_due', f'monitoring:{latest.id}:{interval}')
    db.commit()


def run_cycle(now=None):
    with SessionLocal() as db:
        generate_reminders(db, now or datetime.now(timezone.utc))
        ids = db.scalars(select(CareNotification.id).where(or_(CareNotification.sms_status.in_(RETRYABLE), CareNotification.whatsapp_status.in_(RETRYABLE))).order_by(CareNotification.created_at).limit(100)).all()
        for notification_id in ids:
            deliver(db, notification_id, 'sms')
            deliver(db, notification_id, 'whatsapp')


async def worker():
    while True:
        try:
            await asyncio.to_thread(run_cycle)
        except Exception as exc:
            logger.warning('Care notification cycle failed (%s)', type(exc).__name__)
        await asyncio.sleep(60)
