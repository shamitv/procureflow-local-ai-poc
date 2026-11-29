"""FastAPI application factory — ProcureFlow backend."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import BASE_DIR, get_settings
from .database import check_health, init_db
from .exceptions import AppError
from .logging_config import configure_logging
from .middleware import RequestSizeLimitMiddleware, SecurityHeadersMiddleware
from .routers import approvals, audit, auth, dashboards, departments, export, purchase_orders, quotations, requests, users, vendors

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    # Fail fast on a missing/placeholder JWT secret before serving any traffic
    settings.validate_jwt_secret()
    configure_logging(settings.log_level)
    logger.info("ProcureFlow backend starting (port %d)", settings.backend_port)
    init_db()
    yield
    logger.info("ProcureFlow backend shutting down")


def _error_envelope(code: str, message: str, details=None) -> dict:
    return {"error": {"code": code, "message": message, "details": details}}


def create_app() -> FastAPI:
    app = FastAPI(title="ProcureFlow API", version="1.0.0", description="Enterprise Procurement Management System", lifespan=lifespan)

    settings = get_settings()

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_error_envelope(exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        # Sanitize pydantic errors — drop ctx/raw values that may be non-serializable or leak internals
        sanitized = [
            {"loc": list(err.get("loc", [])), "msg": err.get("msg", "Invalid value"), "type": err.get("type", "validation_error")}
            for err in exc.errors()
        ]
        return JSONResponse(status_code=422, content=_error_envelope("validation_error", "Invalid request data", sanitized))

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError):
        logger.warning("Integrity error on %s %s: %s", request.method, request.url.path, exc.orig if hasattr(exc, "orig") else exc)
        return JSONResponse(status_code=409, content=_error_envelope("constraint_violation", "Database constraint violation — duplicate or invalid reference"))

    @app.exception_handler(OperationalError)
    async def operational_error_handler(request: Request, exc: OperationalError):
        logger.warning("Operational error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(status_code=503, content=_error_envelope("database_unavailable", "Database is temporarily unavailable — please retry"))

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception):
        # Never leak internals to the client; log the full traceback server-side
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content=_error_envelope("internal_server_error", "Internal server error"))

    # Middleware order: last added runs first (outermost). Desired chain:
    # SecurityHeaders → RequestSizeLimit → CORS → routes
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[f"http://127.0.0.1:{settings.frontend_port}", f"http://localhost:{settings.frontend_port}"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.add_middleware(SecurityHeadersMiddleware, cookie_secure=settings.cookie_secure)

    @app.get("/health")
    def health():
        db_ok = check_health()
        status = "healthy" if db_ok else "degraded"
        code = 200 if db_ok else 503
        return JSONResponse(status_code=code, content={"status": status, "service": "procureflow-backend"})

    api = "/api/v1"
    app.include_router(auth.router, prefix=api)
    app.include_router(users.router, prefix=api)
    app.include_router(departments.router, prefix=api)
    app.include_router(requests.router, prefix=api)
    app.include_router(approvals.router, prefix=api)
    app.include_router(vendors.router, prefix=api)
    app.include_router(quotations.router, prefix=api)
    app.include_router(purchase_orders.router, prefix=api)
    app.include_router(dashboards.router, prefix=api)
    app.include_router(audit.router, prefix=api)
    app.include_router(export.router, prefix=api)

    # Serve the built frontend when present (single-origin container deployment).
    # API routes are registered first and take precedence; this fallback only handles
    # non-API GET/HEAD requests that match no route (deep links → index.html).
    # Implemented as an exception handler rather than a catch-all route so temporary
    # routes added after app creation (e.g. tests) are never shadowed.
    dist = BASE_DIR / "frontend" / "dist"
    if dist.is_dir():
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

        @app.exception_handler(StarletteHTTPException)
        async def spa_fallback(request: Request, exc: StarletteHTTPException):
            path = request.url.path
            if request.method in ("GET", "HEAD") and not path.startswith(("/api/", "/health", "/assets/")):
                try:
                    candidate = (dist / path.lstrip("/")).resolve()
                    if candidate.is_file() and candidate.is_relative_to(dist.resolve()):
                        return FileResponse(candidate)
                except ValueError:
                    pass  # malformed path — fall through to index.html
                return FileResponse(dist / "index.html")
            # API / health paths keep the default HTTP exception response unchanged
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

        logger.info("Serving built frontend from %s", dist)
    else:
        logger.info("Frontend build not found at %s — serving API only", dist)

    return app


app = create_app()
