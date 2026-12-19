from fastapi import FastAPI, Response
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
    app = FastAPI(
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

    return app


app = create_app()
