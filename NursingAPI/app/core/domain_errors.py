from fastapi import Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    def __init__(self, status: int, code: str, message: str, **details):
        super().__init__(message)
        self.status = status
        self.code = code
        self.details = details


async def domain_error_handler(request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status, content={
        "error": exc.code,
        "message": str(exc),
        "request_id": getattr(request.state, "request_id", None),
        **exc.details,
    })
