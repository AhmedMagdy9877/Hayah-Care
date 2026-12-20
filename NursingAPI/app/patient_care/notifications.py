import asyncio
import base64
import logging
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select

from app.auth.models import AdminRole, AdminUser
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.rate_limit import hit
from app.patient_care import repository as repo, service as svc
from app.patient_care.models import CareAccount, CareAppointment, CareNotification, Patient, PatientAccess
from app.service_requests.notifications import _send_sms

logger = logging.getLogger(__name__)
RETRYABLE = ('pending', 'not_configured', 'rate_limited')


def configuration():
    sms = bool(settings.SMS_PROVIDER == 'twilio' and settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER) or bool(settings.SMS_PROVIDER == 'webhook' and settings.SMS_WEBHOOK_URL)
    whatsapp = all((settings.WHATSAPP_ACCOUNT_SID, settings.WHATSAPP_AUTH_TOKEN, settings.WHATSAPP_FROM_NUMBER, settings.WHATSAPP_CONTENT_SID))
    return {'worker_enabled': settings.CARE_NOTIFICATION_WORKER_ENABLED, 'sms_configured': sms, 'whatsapp_configured': whatsapp, 'visit_reminder_minutes': settings.CARE_VISIT_REMINDER_MINUTES}


def generic_message():
    return 'حياة كير: يوجد إشعار جديد في حسابك. سجّل الدخول إلى بوابة حياة كير الآمنة للاطلاع على التفاصيل.'


def send_whatsapp(phone):
    if not configuration()['whatsapp_configured']:
        return 'not_configured'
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
            response.read()
        return 'accepted'
    except Exception as exc:
        logger.warning('WhatsApp submission outcome unknown (%s)', type(exc).__name__)
        return 'unknown'


def recipient(db, row):
    kind, account_id = row.recipient.split(':')
    if kind == 'admin':
        account = db.get(AdminUser, int(account_id))
        return bool(account and account.is_active and account.role in (AdminRole.owner, AdminRole.admin)), None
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
        status = 'accepted' if accepted else 'rate_limited' if result == 'RATE_LIMITED' else 'not_configured' if result in ('NOT_CONFIGURED', 'INCOMPLETE_CONFIG') else 'unknown'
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
