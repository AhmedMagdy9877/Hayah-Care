import os
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, JsonConfigSettingsSource, SettingsConfigDict


class Settings(BaseSettings):
    # --- infrastructure ---
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"

    # --- security ---
    SECRET_KEY: str = Field(min_length=32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    CORS_ORIGINS: str = "http://localhost:3000"  # comma separated
    ENVIRONMENT: Literal["development", "production"] = "development"

    # --- app behaviour ---
    APP_TIMEZONE: str = "Africa/Cairo"
    CACHE_TTL_SECONDS: int = 300
    CONSENT_TEXT_VERSION: str = "2026-12-v1"

    # --- rate limits (Redis) ---
    REQUEST_RATE_LIMIT_PER_IP: int = 5
    REQUEST_RATE_LIMIT_PER_PHONE: int = 3
    REQUEST_RATE_LIMIT_WINDOW_SECONDS: int = 3600
    LOGIN_RATE_LIMIT: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 900

    # --- optional new-request email notification ---
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str | None = None
    SMTP_STARTTLS: bool = True
    NOTIFY_EMAIL_TO: str | None = None
    ADMIN_DASHBOARD_URL: str | None = None
    NOTIFY_MAX_PER_HOUR: int = Field(default=20, ge=1)

    # --- optional Telegram bot mobile alerts (free instant push) ---
    TELEGRAM_BOT_TOKEN: str | None = None
    TELEGRAM_CHAT_ID: str | None = None

    # --- optional customer SMS notifications (twilio | webhook) ---
    SMS_PROVIDER: Literal["", "twilio", "webhook"] = ""
    SMS_WEBHOOK_URL: str | None = None
    SMS_WEBHOOK_TOKEN: str | None = None
    TWILIO_ACCOUNT_SID: str | None = None
    TWILIO_AUTH_TOKEN: str | None = None
    TWILIO_FROM_NUMBER: str | None = None
    SMS_MAX_PER_HOUR: int = Field(default=60, ge=1)
    SMS_BRAND_NAME: str = "حياة كير"

    CARE_UPLOAD_DIR: str = "var/care_uploads"
    CARE_UPLOAD_MAX_BYTES: int = Field(default=10 * 1024 * 1024, ge=1024, le=25 * 1024 * 1024)
    CARE_PORTAL_URL: str | None = None
    WHATSAPP_ACCOUNT_SID: str | None = None
    WHATSAPP_AUTH_TOKEN: str | None = None
    WHATSAPP_FROM_NUMBER: str | None = None
    WHATSAPP_CONTENT_SID: str | None = None
    CARE_NOTIFICATION_WORKER_ENABLED: bool = True
    CARE_VISIT_REMINDER_MINUTES: int | None = Field(default=None, ge=1, le=10080)
    CARE_NOTIFICATION_CONFIG_FILE: str = "var/care-notifications.json"
    CARE_ADMIN_SMS_PHONES: dict[str, str] = Field(default_factory=dict)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings):
        private = JsonConfigSettingsSource(settings_cls, json_file=os.environ.get('CARE_NOTIFICATION_CONFIG_FILE', 'var/care-notifications.json'))()
        messaging = {'SMS_PROVIDER', 'TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN', 'TWILIO_FROM_NUMBER', 'CARE_ADMIN_SMS_PHONES', 'CARE_VISIT_REMINDER_MINUTES'}
        return init_settings, env_settings, lambda: {key: value for key, value in private.items() if key in messaging}, dotenv_settings, file_secret_settings

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.ENVIRONMENT != "production":
            return self

        secret = self.SECRET_KEY.lower()
        if any(marker in secret for marker in ("change-me", "generate-a-random", "your_")):
            raise ValueError("SECRET_KEY must be a unique random value in production")

        origins = self.cors_origins_list
        if not origins or any(
            not origin.startswith("https://")
            or any(host in origin.lower() for host in ("localhost", "127.0.0.1"))
            or "*" in origin
            for origin in origins
        ):
            raise ValueError("Production CORS_ORIGINS must contain only public HTTPS origins")

        return self


settings = Settings() # type: ignore[call-arg]  # values come from .env
