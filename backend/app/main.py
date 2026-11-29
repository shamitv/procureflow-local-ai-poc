"""FastAPI application factory — ProcureFlow backend."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError

from .config import get_settings
from .database import check_health, init_db
from .exceptions import AppError
from .logging_config import configure_logging
from .routers import approvals, audit, auth, dashboards, departments, export, purchase_orders, quotations, requests, users, vendors

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("ProcureFlow backend starting (port %d)", settings.backend_port)
    init_db()
    yield
    logger.info("ProcureFlow backend shutting down")


def create_app() -> FastAPI:
    app = FastAPI(title="ProcureFlow API", version="1.0.0", description="Enterprise Procurement Management System", lifespan=lifespan)

    settings = get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[f"http://127.0.0.1:{settings.frontend_port}", f"http://localhost:{settings.frontend_port}"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}})

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError):
        logger.warning("Integrity error on %s %s: %s", request.method, request.url.path, exc.orig if hasattr(exc, "orig") else exc)
        return JSONResponse(status_code=409, content={"error": {"code": "constraint_violation", "message": "Database constraint violation — duplicate or invalid reference", "details": None}})

    @app.exception_handler(OperationalError)
    async def operational_error_handler(request: Request, exc: OperationalError):
        logger.warning("Operational error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(status_code=503, content={"error": {"code": "database_unavailable", "message": "Database is temporarily unavailable — please retry", "details": None}})

    @app.get("/health")
    def health():
        db_ok = check_health()
        status = "healthy" if db_ok else "degraded"
        code = 200 if db_ok else 503
        return JSONResponse(status_code=code, content={"status": status, "database": "up" if db_ok else "down", "service": "procureflow-backend"})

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

    return app


app = create_app()
