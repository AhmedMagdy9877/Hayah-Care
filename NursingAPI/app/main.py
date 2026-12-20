import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from redis.exceptions import RedisError
from sqlalchemy import text

from app.api.v1.routes import router as v1_router
from app.core.config import Settings, settings
from app.core.database import engine
from app.core.handlers import exception_handlers
from app.core.domain_errors import DomainError, domain_error_handler
from app.core.redis import redis_client
from app.middleware.tracking import tracking_middleware

# Import all models so relationships are registered
from app import models  # noqa: F401


def create_app(app_settings: Settings = settings):
    @asynccontextmanager
    async def lifespan(app):
        from app.patient_care.notifications import worker
        task = asyncio.create_task(worker()) if app_settings.CARE_NOTIFICATION_WORKER_ENABLED else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(
        lifespan=lifespan,
        title="Hayah Care API",
        version="1.0.0",
        docs_url=None if app_settings.ENVIRONMENT == "production" else "/docs",
        redoc_url=None if app_settings.ENVIRONMENT == "production" else "/redoc",
        openapi_url=None if app_settings.ENVIRONMENT == "production" else "/openapi.json"
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"]
    )

    app.middleware("http")(tracking_middleware)

    @app.middleware("http")
    async def private_care_responses(request, call_next):
        if request.method == 'POST' and request.url.path.startswith('/api/v1/care/patients/') and request.url.path.endswith('/documents'):
            content_length = request.headers.get('content-length')
            if content_length is None:
                return JSONResponse({'code': 'LENGTH_REQUIRED', 'message': 'Upload a file with a known content length.'}, status_code=411, headers={'Cache-Control': 'no-store'})
            try:
                length = int(content_length)
            except ValueError:
                return JSONResponse({'code': 'INVALID_LENGTH', 'message': 'Invalid upload content length.'}, status_code=400, headers={'Cache-Control': 'no-store'})
            if length < 0 or length > app_settings.CARE_UPLOAD_MAX_BYTES + 65536:
                return JSONResponse({'code': 'FILE_TOO_LARGE', 'message': 'Upload exceeds the request limit.'}, status_code=413, headers={'Cache-Control': 'no-store'})
        response = await call_next(request)
        if request.url.path.startswith("/api/v1/care"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.add_exception_handler(DomainError, domain_error_handler)

    for exception_class, handler in exception_handlers.items():
        app.add_exception_handler(
            exception_class,
            handler
        )

    app.include_router(
        v1_router,
        prefix="/api/v1"
    )

    @app.get("/health", tags=["Health"])
    def health(response: Response):
        database_ok = True
        redis_ok = True

        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            database_ok = False

        try:
            redis_client.ping()
        except RedisError:
            redis_ok = False

        # Redis is optional (cache / rate limit fail open); the DB is not.
        if not database_ok:
            response.status_code = 503

        return {
            "status": "ok" if database_ok else "down",
            "database": database_ok,
            "redis": redis_ok
        }

    app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="frontend")
    return app


app = create_app()
