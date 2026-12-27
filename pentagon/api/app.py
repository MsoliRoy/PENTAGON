from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from pentagon.core.config import settings
from pentagon.engineering.router import router as engineering_router
from pentagon.foresight.router import router as foresight_router
from pentagon.governance.approval_router import router as approval_router
from pentagon.governance.router import router as audit_router
from pentagon.health.router import router as health_router
from pentagon.identity.passkeys_router import router as passkeys_router
from pentagon.identity.router import router as identity_router
from pentagon.runtime.router import router as runtime_router
from pentagon.work.agents_router import router as agents_router
from pentagon.work.objectives_router import router as objectives_router


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url="/redoc" if settings.environment != "production" else None,
    )

    @app.exception_handler(RequestValidationError)
    async def request_validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        # Never echo raw rejected input: it may contain NaN/Infinity, secrets,
        # or large attacker-controlled objects that cannot be safely serialised.
        errors = [
            {
                "loc": list(error.get("loc", ())),
                "msg": str(error.get("msg", "Invalid request."))[:300],
                "type": str(error.get("type", "value_error"))[:120],
            }
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": errors})

    app.include_router(health_router)
    app.include_router(identity_router, prefix=settings.api_prefix)
    app.include_router(passkeys_router, prefix=settings.api_prefix)
    app.include_router(objectives_router, prefix=settings.api_prefix)
    app.include_router(agents_router, prefix=settings.api_prefix)
    app.include_router(audit_router, prefix=settings.api_prefix)
    app.include_router(approval_router, prefix=settings.api_prefix)
    app.include_router(runtime_router, prefix=settings.api_prefix)
    app.include_router(engineering_router, prefix=settings.api_prefix)
    app.include_router(foresight_router, prefix=settings.api_prefix)
    return app
