from fastapi import FastAPI

from pentagon.core.config import settings
from pentagon.health.router import router as health_router
from pentagon.identity.router import router as identity_router


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url="/redoc" if settings.environment != "production" else None,
    )
    app.include_router(health_router)
    app.include_router(identity_router, prefix=settings.api_prefix)
    return app
