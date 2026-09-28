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
from app.core.redis import close_redis, init_redis
from app.db.session import engine
from app.middleware.request_id import RequestIDMiddleware

logger = get_logger(__name__)


# ── Rate limiter (shared across all endpoints) ───────────── #
_storage_uri = "memory://" if (settings.is_production and "localhost" in settings.redis_url) else (
    settings.redis_url if settings.redis_url.startswith(("redis://", "rediss://")) else "memory://"
)
limiter = Limiter(
    key_func=get_remote_address,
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

    # Initialize DB tables automatically on startup
    try:
        import app.models  # noqa: F401
        from app.db.base import Base
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized successfully")
    except Exception as exc:
        logger.warning("Database initialization failed", error=str(exc))

    # Initialize Redis connection pool
    try:
        await init_redis()
    except Exception as exc:
        logger.warning("Redis initialization failed", error=str(exc))

    yield  # Application runs here

    logger.info("VerdictIQ backend shutting down")
    await close_redis()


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

    # ── Global exception handler ──────────────────────────── #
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
                "message": "An internal server error occurred",
                "detail": str(exc),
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
    @app.get("/health", tags=["health"], include_in_schema=False)
    async def health_check() -> dict[str, Any]:
        db_status = "ok"
        redis_status = "ok"

        # Check DB
        try:
            from sqlalchemy import text
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        except Exception:
            db_status = "unreachable"

        # Check Redis
        try:
            from redis.asyncio import Redis

            from app.core.redis import get_redis_pool
            client = Redis(connection_pool=get_redis_pool())
            await client.ping()
            await client.aclose()
        except Exception:
            redis_status = "unreachable"

        overall_status = "ok" if (db_status == "ok" and redis_status == "ok") else "degraded"

        return {
            "status": overall_status,
            "version": settings.app_version,
            "components": {
                "database": db_status,
                "redis": redis_status,
            },
        }

    return app


app = create_app()

