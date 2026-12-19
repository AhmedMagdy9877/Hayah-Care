from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    ServiceNotFoundError,
    ServiceAlreadyExistsError,
    ServiceNotAvailableError,
    AreaNotFoundError,
    AreaAlreadyExistsError,
    RequestNotFoundError,
    InvalidStatusTransitionError,
    SiteSettingsNotFoundError,
    InvalidCredentialsError,
    WrongCurrentPasswordError,
    NotAuthenticatedError,
    PermissionDeniedError,
    AdminUserNotFoundError,
    RateLimitExceededError
)


def _request_id(request: Request):
    return getattr(request.state, "request_id", None)


def create_error_handler(
    status_code: int,
    error_code: str,
    headers: dict[str, str] | None = None
):
    async def handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=status_code,
            headers=headers,
            content={
                "error": error_code,
                "message": str(exc),
                "request_id": _request_id(request)
            }
        )

    return handler


async def rate_limit_handler(request: Request, exc: RateLimitExceededError):
    return JSONResponse(
        status_code=429,
        headers={"Retry-After": str(exc.retry_after)},
        content={
            "error": "RATE_LIMIT_EXCEEDED",
            "message": str(exc),
            "retry_after_seconds": exc.retry_after,
            "request_id": _request_id(request)
        }
    )


async def validation_handler(request: Request, exc: RequestValidationError):
    """
    Same JSON shape as every other error, with one Arabic/clear message per
    field so the frontend can show it under the right input.
    Deliberately does NOT echo the submitted values back (they may be personal data).
    """
    fields: dict[str, str] = {}

    for error in exc.errors():
        location = [
            str(part) for part in error["loc"]
            if part not in ("body", "query", "path")
        ]

        name = ".".join(location) or "request"

        # our own validators raise ValueError => pydantic prefixes this
        message = error["msg"].removeprefix("Value error, ")

        fields.setdefault(name, message)

    return JSONResponse(
        status_code=422,
        content={
            "error": "VALIDATION_ERROR",
            "message": "Some fields are invalid",
            "fields": fields,
            "request_id": _request_id(request)
        }
    )


BEARER = {"WWW-Authenticate": "Bearer"}

exception_handlers = {
    ServiceNotFoundError: create_error_handler(404, "SERVICE_NOT_FOUND"),
    ServiceAlreadyExistsError: create_error_handler(409, "SERVICE_ALREADY_EXISTS"),
    ServiceNotAvailableError: create_error_handler(409, "SERVICE_NOT_AVAILABLE"),

    AreaNotFoundError: create_error_handler(404, "AREA_NOT_FOUND"),
    AreaAlreadyExistsError: create_error_handler(409, "AREA_ALREADY_EXISTS"),

    RequestNotFoundError: create_error_handler(404, "REQUEST_NOT_FOUND"),
    InvalidStatusTransitionError: create_error_handler(409, "INVALID_STATUS_TRANSITION"),

    SiteSettingsNotFoundError: create_error_handler(404, "SITE_SETTINGS_NOT_FOUND"),

    InvalidCredentialsError: create_error_handler(401, "INVALID_CREDENTIALS", BEARER),
    WrongCurrentPasswordError: create_error_handler(400, "WRONG_CURRENT_PASSWORD"),
    NotAuthenticatedError: create_error_handler(401, "NOT_AUTHENTICATED", BEARER),
    PermissionDeniedError: create_error_handler(403, "PERMISSION_DENIED"),
    AdminUserNotFoundError: create_error_handler(404, "ADMIN_USER_NOT_FOUND"),

    RateLimitExceededError: rate_limit_handler,
    RequestValidationError: validation_handler
}
