from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from pentagon.core.config import settings
from pentagon.governance.approval_router import router as approval_router
from pentagon.governance.router import router as audit_router
from pentagon.health.router import router as health_router
from pentagon.identity.passkeys_router import router as passkeys_router
from pentagon.identity.router import router as identity_router
from pentagon.integrations.router import router as integrations_router
from pentagon.runtime.router import router as runtime_router
from pentagon.work.agents_router import router as agents_router
from pentagon.work.objectives_router import router as objectives_router

_CORRELATION_HEADER = "X-Correlation-ID"


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url="/redoc" if settings.environment != "production" else None,
    )

    allowed_origins = settings.cors_origin_list
    if allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=[
                "Accept",
                "Authorization",
                "Content-Type",
                "X-Correlation-ID",
                "X-Organisation-ID",
                "X-Workspace-ID",
            ],
            expose_headers=[_CORRELATION_HEADER, "Retry-After"],
            max_age=600,
        )

    @app.middleware("http")
    async def correlation_and_security_headers(request: Request, call_next):
        incoming = (request.headers.get(_CORRELATION_HEADER) or "").strip()
        correlation_id = incoming[:128] if incoming and incoming.isascii() else uuid4().hex
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers[_CORRELATION_HEADER] = correlation_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
        )
        response.headers.setdefault("Cache-Control", "no-store")
        if settings.environment.lower() == "production":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
        return response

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
    app.include_router(integrations_router, prefix=settings.api_prefix)
    app.include_router(runtime_router, prefix=settings.api_prefix)
    return app
