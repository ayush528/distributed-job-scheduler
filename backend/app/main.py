"""
FastAPI application factory.

Responsibilities:
  - Create and configure the FastAPI instance
  - Register lifespan (startup/shutdown) events
  - Mount all feature routers under /api/v1
  - Register global exception handlers
  - Configure CORS middleware
  - Add request-ID middleware for distributed tracing
"""
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging, get_logger
from app.db.session import close_db

logger = get_logger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Runs startup logic, yields control to the app, then runs shutdown logic.
    """
    # Startup
    configure_logging()
    logger.info(
        "Starting %s v%s [%s]",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.ENVIRONMENT,
    )
    yield
    # Shutdown
    logger.info("Shutting down — closing DB connection pool.")
    await close_db()


# ── Error response schema ─────────────────────────────────────────────────────

def _error_response(
    status_code: int,
    error_code: str,
    message: str,
    detail: Any = None,
) -> JSONResponse:
    import json as _json
    body: dict[str, Any] = {
        "error": error_code,
        "error_code": error_code,
        "message": message,
    }
    if detail is not None:
        # Sanitize detail — Pydantic v2 error dicts may contain non-JSON objects
        try:
            body["detail"] = _json.loads(_json.dumps(detail, default=str))
        except Exception:
            body["detail"] = str(detail)
    return JSONResponse(status_code=status_code, content=body)


# ── App factory ───────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Production-grade Distributed Job Scheduler API. "
            "Supports immediate, delayed, scheduled, cron, and batch jobs "
            "with priority queues, retry policies, and dead letter queues."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Request ID middleware ─────────────────────────────────────────────────
    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    # ── Exception handlers ────────────────────────────────────────────────────

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "AppError: %s",
            exc.message,
            extra={"error_code": exc.error_code, "path": request.url.path},
        )
        return _error_response(
            status_code=exc.status_code,
            error_code=exc.error_code,
            message=exc.message,
            detail=exc.detail,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return _error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="VALIDATION_ERROR",
            message="Request validation failed.",
            detail=exc.errors(),
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception on %s", request.url.path)
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="INTERNAL_ERROR",
            message="An unexpected error occurred.",
        )

    # ── Health endpoint ───────────────────────────────────────────────────────

    @app.get(
        "/health",
        tags=["Health"],
        summary="Health check",
        response_description="Service health status",
    )
    async def health() -> dict:
        return {
            "status": "ok",
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
        }

    # ── Routers ───────────────────────────────────────────────────────────────
    from app.auth.router import router as auth_router
    from app.organizations.router import router as org_router
    from app.projects.router import router as project_router
    from app.queues.router import router as queue_router
    from app.retries.router import router as retry_router
    from app.jobs.router import router as job_router
    from app.dlq.router import router as dlq_router
    from app.logs.router import router as logs_router
    from app.metrics.router import router as metrics_router

    prefix = settings.API_V1_PREFIX
    app.include_router(auth_router, prefix=prefix)
    app.include_router(org_router, prefix=prefix)
    app.include_router(project_router, prefix=prefix)
    app.include_router(queue_router, prefix=prefix)
    app.include_router(retry_router, prefix=prefix)
    app.include_router(job_router, prefix=prefix)
    app.include_router(dlq_router, prefix=prefix)
    app.include_router(logs_router, prefix=prefix)
    app.include_router(metrics_router, prefix=prefix)

    return app


app = create_app()