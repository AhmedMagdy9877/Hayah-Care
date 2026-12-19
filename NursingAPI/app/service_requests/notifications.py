import base64
import json
import logging
import smtplib
import ssl
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.core.rate_limit import hit

logger = logging.getLogger(__name__)

STATUS_LABELS_AR = {
    "new": "جديد",
    "contacted": "تم التواصل",
    "confirmed": "مؤكد",
    "completed": "مكتمل",
    "cancelled": "ملغي",
}


def _to_local_time(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(ZoneInfo(settings.APP_TIMEZONE))


def _to_e164_eg(phone: str) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if digits.startswith("0020"):
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = "20" + digits[1:]
    elif not digits.startswith("20") and len(digits) == 10:
        digits = "20" + digits
    return "+" + digits


def send_new_request_email(
    service_title: str,
    area_text: str,
    created_at: datetime
) -> None:
    if not settings.SMTP_HOST or not settings.NOTIFY_EMAIL_TO:
        return

    try:
        allowed, _ = hit(
            "rl:notify:new-request:hour",
            settings.NOTIFY_MAX_PER_HOUR,
            3600
        )
        if not allowed:
            logger.info("New-request email notification throttled")
            return

        local_time = _to_local_time(created_at)

        body = [
            "وصل طلب جديد لخدمة التمريض المنزلي.",
            f"الخدمة: {service_title}",
            f"المنطقة: {area_text}",
            f"وقت استلام الطلب: {local_time:%Y-%m-%d %H:%M}",
        ]
        if settings.ADMIN_DASHBOARD_URL:
            body.append(f"لوحة التحكم: {settings.ADMIN_DASHBOARD_URL}")

        message = EmailMessage()
        message["Subject"] = "طلب جديد لخدمة التمريض المنزلي"
        message["From"] = settings.SMTP_FROM or settings.SMTP_USER or settings.NOTIFY_EMAIL_TO
        message["To"] = settings.NOTIFY_EMAIL_TO
        message.set_content("\n".join(body))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as client:
            if settings.SMTP_STARTTLS:
                client.starttls(context=ssl.create_default_context())
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                client.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            client.send_message(message)
    except Exception as exc:
        # SMTP errors may contain addresses or provider details; keep logs free
        # of request and account data.
        logger.warning("New-request email notification failed (%s)", type(exc).__name__)


def send_telegram_alert(text: str, rate_limit_key: str) -> None:
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_CHAT_ID:
        return

    try:
        allowed, _ = hit(rate_limit_key, settings.NOTIFY_MAX_PER_HOUR, 3600)
        if not allowed:
            logger.info("Telegram notification throttled")
            return

        url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = json.dumps({
            "chat_id": settings.TELEGRAM_CHAT_ID,
            "text": text,
            "disable_web_page_preview": True,
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()
    except Exception as exc:
        # Never log bot token, chat_id, request body, or response contents.
        logger.warning("Telegram notification failed (%s)", type(exc).__name__)


def send_new_request_telegram(
    service_title: str,
    area_text: str,
    created_at: datetime,
    request_id: int | None = None,
) -> None:
    local_time = _to_local_time(created_at)
    lines = ["📩 طلب جديد — حياة كير"]
    if request_id is not None:
        lines.append(f"رقم الطلب: #{request_id}")
    lines.extend([
        f"الخدمة: {service_title}",
        f"المنطقة: {area_text}",
        f"الوقت: {local_time:%Y-%m-%d %H:%M}",
    ])
    if settings.ADMIN_DASHBOARD_URL:
        lines.append(f"لوحة التحكم: {settings.ADMIN_DASHBOARD_URL}")
    send_telegram_alert("\n".join(lines), "rl:notify:telegram:new-request:hour")


def send_request_update_telegram(
    request_id: int,
    service_title: str,
    area_text: str,
    status_value: str,
    event_title: str = "تحديث طلب",
    scheduled_at: datetime | None = None,
    staff_name: str | None = None,
) -> None:
    status_ar = STATUS_LABELS_AR.get(status_value, status_value)
    lines = [
        f"🔔 {event_title} — حياة كير",
        f"رقم الطلب: #{request_id}",
        f"الحالة: {status_ar}",
        f"الخدمة: {service_title}",
        f"المنطقة: {area_text}",
    ]
    if staff_name:
        lines.append(f"مقدم الخدمة: {staff_name}")
    if scheduled_at is not None:
        local_when = _to_local_time(scheduled_at)
        lines.append(f"الموعد: {local_when:%Y-%m-%d %H:%M}")
    if settings.ADMIN_DASHBOARD_URL:
        lines.append(f"لوحة التحكم: {settings.ADMIN_DASHBOARD_URL}")
    send_telegram_alert("\n".join(lines), "rl:notify:telegram:update:hour")


def _send_sms(phone: str, body: str) -> tuple[bool, str]:
    provider = (settings.SMS_PROVIDER or "").strip().lower()
    if not provider:
        return False, "NOT_CONFIGURED"
    if not phone:
        return False, "MISSING_PHONE"

    try:
        allowed_global, _ = hit("rl:notify:sms:hour", settings.SMS_MAX_PER_HOUR, 3600)
        if not allowed_global:
            logger.info("SMS notification throttled (global)")
            return False, "RATE_LIMITED"

        to_e164 = _to_e164_eg(phone)
        allowed_phone, _ = hit(f"rl:notify:sms:phone:{to_e164}", 6, 3600)
        if not allowed_phone:
            logger.info("SMS notification throttled (recipient)")
            return False, "RATE_LIMITED"

        if provider == "twilio":
            if not (settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER):
                logger.warning("SMS provider twilio selected but credentials are incomplete")
                return False, "INCOMPLETE_CONFIG"
            url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
            data = urllib.parse.urlencode({
                "To": to_e164,
                "From": settings.TWILIO_FROM_NUMBER,
                "Body": body,
            }).encode("utf-8")
            basic = base64.b64encode(
                f"{settings.TWILIO_ACCOUNT_SID}:{settings.TWILIO_AUTH_TOKEN}".encode("utf-8")
            ).decode("ascii")
            req = urllib.request.Request(
                url,
                data=data,
                headers={
                    "Authorization": f"Basic {basic}",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
            return True, "twilio"
        elif provider == "webhook":
            if not settings.SMS_WEBHOOK_URL:
                logger.warning("SMS provider webhook selected but SMS_WEBHOOK_URL is empty")
                return False, "INCOMPLETE_CONFIG"
            headers = {"Content-Type": "application/json"}
            if settings.SMS_WEBHOOK_TOKEN:
                headers["Authorization"] = f"Bearer {settings.SMS_WEBHOOK_TOKEN}"
            payload = json.dumps({"to": to_e164, "message": body, "sender": settings.SMS_BRAND_NAME}).encode("utf-8")
            req = urllib.request.Request(settings.SMS_WEBHOOK_URL, data=payload, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
            return True, "webhook"
        return False, "UNKNOWN_PROVIDER"
    except Exception as exc:
        # Never log phone numbers, tokens, credentials, or SMS content.
        logger.warning("SMS notification failed (%s)", type(exc).__name__)
        return False, "SEND_FAILED"


def send_manual_customer_sms(phone: str, message: str) -> tuple[bool, str]:
    return _send_sms(phone, message)


def send_new_request_customer_sms(
    phone: str,
    request_id: int,
    service_title: str,
) -> None:
    text = (
        f"{settings.SMS_BRAND_NAME}: تم استلام طلبك رقم #{request_id} "
        f"لخدمة ({service_title}). سنتواصل معك قريبًا لتأكيد الموعد والتفاصيل."
    )
    _send_sms(phone, text)


def send_request_update_customer_sms(
    phone: str,
    request_id: int,
    service_title: str,
    status_value: str,
    scheduled_at: datetime | None = None,
    staff_name: str | None = None,
    final_price: Decimal | None = None,
    event: str = "status",
) -> None:
    if event == "assignment":
        parts = [
            f"{settings.SMS_BRAND_NAME}: تم تعيين مقدم خدمة لطلبك رقم #{request_id} ({service_title})."
        ]
        if staff_name:
            parts.append(f"مقدم الخدمة: {staff_name}.")
        if scheduled_at is not None:
            parts.append(f"الموعد: {_to_local_time(scheduled_at):%Y-%m-%d %H:%M}.")
        _send_sms(phone, " ".join(parts))
        return

    if status_value == "confirmed":
        parts = [f"{settings.SMS_BRAND_NAME}: تم تأكيد طلبك رقم #{request_id} ({service_title})."]
        if staff_name:
            parts.append(f"مقدم الخدمة: {staff_name}.")
        if scheduled_at is not None:
            parts.append(f"الموعد: {_to_local_time(scheduled_at):%Y-%m-%d %H:%M}.")
        if final_price is not None:
            parts.append(f"السعر النهائي: {final_price} جنيه.")
        _send_sms(phone, " ".join(parts))
    elif status_value == "cancelled":
        text = (
            f"{settings.SMS_BRAND_NAME}: تم إلغاء طلبك رقم #{request_id} "
            f"({service_title}). للاستفسار يسعدنا تواصلك معنا."
        )
        _send_sms(phone, text)
    elif status_value == "completed":
        text = (
            f"{settings.SMS_BRAND_NAME}: شكرًا لاختيارك لنا! "
            f"تم إتمام طلبك رقم #{request_id} ({service_title}). نتمنى لكم دوام الصحة."
        )
        _send_sms(phone, text)
