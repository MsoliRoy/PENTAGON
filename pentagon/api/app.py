import logging
import re
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from pentagon.core.config import settings
from pentagon.core.logging import correlation_id_var
from pentagon.engineering.router import router as engineering_router
from pentagon.foresight.router import router as foresight_router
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
_CORRELATION_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_logger = logging.getLogger("pentagon.api")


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
        correlation_id = (
            incoming if _CORRELATION_PATTERN.fullmatch(incoming) else uuid4().hex
        )
        request.state.correlation_id = correlation_id
        token = correlation_id_var.set(correlation_id)
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            _logger.exception(
                "http_request_failed",
                extra={
                    "correlation_id": correlation_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                    "event": "http_request",
                },
            )
            raise
        else:
            _logger.info(
                "http_request",
                extra={
                    "correlation_id": correlation_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                    "event": "http_request",
                },
            )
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
        finally:
            correlation_id_var.reset(token)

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
    app.include_router(engineering_router, prefix=settings.api_prefix)
    app.include_router(foresight_router, prefix=settings.api_prefix)
    return app
