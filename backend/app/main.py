"""
FastAPI application factory.

Creates and configures the full FastAPI application including:
- CORS middleware
- Rate limiting (SlowAPI)
- Request ID middleware
- Security headers
- All API routers
- Startup / shutdown lifecycle events
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.session import engine
from app.middleware.request_id import RequestIDMiddleware

logger = get_logger(__name__)


# ── Rate limiter (shared across all endpoints) ───────────── #
_storage_uri = "memory://"  # single Render instance; no Redis in v3


def client_key(request: Request) -> str:
    """Rate-limit key = the real client IP.

    In production every request arrives through proxies (Cloudflare Pages Function → Render's
    load balancer), so the socket peer is a proxy shared by all users. The first X-Forwarded-For
    entry is the original client (our Pages proxy sets it explicitly). This is a soft abuse guard,
    not an authentication control, so a spoofed header only affects the spoofer's own bucket.
    """
    forwarded = request.headers.get("x-forwarded-for", "")
    first = forwarded.split(",")[0].strip()
    return first or get_remote_address(request)


limiter = Limiter(
    key_func=client_key,
    default_limits=[settings.rate_limit_default],
    storage_uri=_storage_uri,
    swallow_errors=True,
)


# ── Lifespan (startup / shutdown) ────────────────────────── #
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and shutdown lifecycle events."""
    configure_logging()
    logger.info(
        "VerdictIQ backend starting",
        env=settings.app_env,
        version=settings.app_version,
        debug=settings.debug,
    )

    # SQLite (local dev): create tables automatically. Postgres: schema is owned by Alembic
    # (`alembic upgrade head` runs before the server in render.yaml).
    if settings.database_url.startswith("sqlite"):
        try:
            import app.models  # noqa: F401
            from app.db.base import Base
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("Database tables initialized successfully")
        except Exception as exc:
            logger.warning("Database initialization failed", error=str(exc))
    else:
        logger.info("Schema managed by Alembic migrations")

    # Sessions left mid-pipeline by a restart/spin-down can never finish: mark them honestly.
    try:
        from app.services.research_pipeline import mark_interrupted_sessions

        interrupted = await mark_interrupted_sessions()
        if interrupted:
            logger.warning("Marked interrupted research sessions as error", count=interrupted)
    except Exception as exc:
        logger.warning("Could not reconcile interrupted sessions", error=str(exc))

    # Public demo account used by "Use demo account" on the sign-in page.
    try:
        from app.services.demo_account import ensure_demo_account

        await ensure_demo_account()
    except Exception as exc:
        logger.warning("Could not ensure the demo account", error=str(exc))

    yield  # Application runs here

    logger.info("VerdictIQ backend shutting down")


# ── Application factory ───────────────────────────────────── #
def create_app() -> FastAPI:
    app = FastAPI(
        title="VerdictIQ API",
        description="AI-powered legal research and precedent analysis API for Indian law",
        version=settings.app_version,
        docs_url="/api/docs" if settings.is_development else None,
        redoc_url="/api/redoc" if settings.is_development else None,
        openapi_url="/api/openapi.json" if settings.is_development else None,
        lifespan=lifespan,
    )

    # ── Rate limiting ─────────────────────────────────────── #
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]
    app.add_middleware(SlowAPIMiddleware)

    # ── CORS ──────────────────────────────────────────────── #
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,          # Required for withCredentials cookies
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    # ── Request state initialization for rate limiting ────── #
    @app.middleware("http")
    async def init_request_state(request: Request, call_next: Any) -> Any:  # noqa: ANN401
        request.state.view_rate_limit = None
        return await call_next(request)

    # ── Request ID tracing ────────────────────────────────── #
    app.add_middleware(RequestIDMiddleware)

    # ── Security headers ──────────────────────────────────── #
    @app.middleware("http")
    async def add_security_headers(request: Request, call_next: Any) -> Any:  # noqa: ANN401
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data: https:; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'"
        )
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )
        return response

    # ── AI unavailable → honest 503 (never a fabricated answer) ── #
    from app.services.ai.exceptions import AIException, AIUnavailableError

    def _cors_headers(request: Request) -> dict[str, str]:
        origin = request.headers.get("origin")
        return {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Credentials": "true"} if origin else {}

    @app.exception_handler(AIUnavailableError)
    async def ai_unavailable_handler(request: Request, exc: AIUnavailableError) -> JSONResponse:
        logger.warning("AI unavailable", path=request.url.path, attempts=exc.attempts)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "code": "AI_UNAVAILABLE",
                "message": "The AI service is temporarily unavailable, so no answer was generated. Please try again shortly.",
                "detail": "AI_UNAVAILABLE",
            },
            headers={**_cors_headers(request), "Retry-After": "30"},
        )

    @app.exception_handler(AIException)
    async def ai_error_handler(request: Request, exc: AIException) -> JSONResponse:
        logger.warning("AI error", path=request.url.path, error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={
                "code": "AI_ERROR",
                "message": "The AI model returned an unusable response. Please retry.",
                "detail": "AI_ERROR",
            },
            headers=_cors_headers(request),
        )

    # ── PDF uploads: clear 4xx answers instead of a 500 ───── #
    from app.services.storage.exceptions import InvalidPdfError, PdfTooLargeError

    @app.exception_handler(PdfTooLargeError)
    async def pdf_too_large_handler(request: Request, exc: PdfTooLargeError) -> JSONResponse:
        return JSONResponse(
            status_code=413,  # Content Too Large
            content={"code": "PDF_TOO_LARGE", "message": exc.message, "detail": exc.message},
            headers=_cors_headers(request),
        )

    @app.exception_handler(InvalidPdfError)
    async def invalid_pdf_handler(request: Request, exc: InvalidPdfError) -> JSONResponse:
        message = "This file could not be read as a PDF. It may be damaged, password-protected or empty."
        return JSONResponse(
            status_code=422,  # Unprocessable Content
            content={"code": "INVALID_PDF", "message": message, "detail": message},
            headers=_cors_headers(request),
        )

    # ── Global exception handler ──────────────────────────── #
    # The exception itself goes to the log, never to the client: its text can expose internals.
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "Unhandled exception",
            path=request.url.path,
            method=request.method,
            error=str(exc),
            exc_info=True,
        )
        origin = request.headers.get("origin")
        response_headers: dict[str, str] = {}
        if origin:
            response_headers["Access-Control-Allow-Origin"] = origin
            response_headers["Access-Control-Allow-Credentials"] = "true"

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "code": "INTERNAL_ERROR",
                "message": "An internal server error occurred",
                "detail": "An internal server error occurred",
            },
            headers=response_headers,
        )

    # ── Routers ───────────────────────────────────────────── #
    from app.api.v1.router import api_router
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    # ── Root endpoint ─────────────────────────────────────── #
    @app.get("/", include_in_schema=False)
    async def root_index() -> dict[str, Any]:
        return {
            "name": settings.app_name,
            "status": "online",
            "version": settings.app_version,
            "environment": settings.app_env,
            "docsUrl": "/api/docs" if settings.is_development else None,
            "healthUrl": "/health",
        }

    # ── Health check ──────────────────────────────────────── #
    # /api/health: same check, reachable through the web app's /api proxy (used to wake the free-tier instance).
    @app.get("/health", tags=["health"], include_in_schema=False)
    @app.get("/api/health", tags=["health"], include_in_schema=False)
    async def health_check() -> dict[str, Any]:
        db_status = "ok"
        try:
            from sqlalchemy import text
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        except Exception:
            db_status = "unreachable"

        from app.services.ai import create_ai_provider

        chain = create_ai_provider()
        llm_providers = [p.provider_name for p in getattr(chain, "providers", []) if p.is_configured()]

        overall_status = "ok" if (db_status == "ok" and llm_providers) else "degraded"
        return {
            "status": overall_status,
            "version": settings.app_version,
            "components": {
                "database": db_status,
                "llm": "configured" if llm_providers else "not_configured",
                "llmProviders": llm_providers,
            },
        }

    return app


app = create_app()

