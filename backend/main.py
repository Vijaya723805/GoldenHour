import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import settings
from app.core.exceptions import (
    GoldenHourException, 
    SensitiveDataViolationException,
    InvalidFileException,
    ResourceNotFoundException,
    goldenhour_exception_handler,
    validation_exception_handler
)
from app.api.router import api_router
from app.db.migration_status import get_migration_status
from app.services.case_tracking_service import case_tracking_service
from scripts.migrate_supabase import cmd_apply


async def _reminder_scheduler_loop():
    """Background task polling every 30s to dispatch 30-minute overdue step reminders."""
    while True:
        try:
            case_tracking_service.evaluate_all_active_reminders()
        except Exception as exc:
            print(f"[ReminderScheduler] Error evaluating reminders: {exc}")
        await asyncio.sleep(settings.REMINDER_CHECK_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    mig_status = get_migration_status(force_refresh=True)
    if mig_status["status"] == "up_to_date":
        print("[Migrations] Supabase schema is up to date.")
    else:
        print(
            f"[Migrations] Status={mig_status['status']} "
            f"pending={mig_status['pending_migrations']} "
            f"missing_tables={mig_status['missing_tables']} "
            f"missing_rpcs={mig_status['missing_rpcs']}"
        )
        if settings.AUTO_APPLY_MIGRATIONS and mig_status["status"] == "pending":
            rc = cmd_apply(dry_run=False, as_json=False)
            if rc != 0:
                raise RuntimeError(
                    "AUTO_APPLY_MIGRATIONS=true failed; refusing to start with unapplied/failed migrations."
                )

    task = asyncio.create_task(_reminder_scheduler_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "GoldenHour API: AI-Powered UPI Fraud Reporting and Emergency Assistance Platform. "
        "Built for rapid Golden-Hour intervention, automated screenshot transaction parsing, "
        "and victim complaint drafting."
    ),
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan,
)

# Configure CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Custom Exception Handlers
app.add_exception_handler(GoldenHourException, goldenhour_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)


@app.exception_handler(Exception)
async def sanitized_unhandled_exception_handler(request: Request, exc: Exception):
    """Prevents unhandled errors from leaking stack traces, credentials, or internal paths."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": {
                "message": "An unexpected internal error occurred. Please retry or contact support.",
                "type": "InternalServerError",
            },
        },
    )

# Include API v1 Router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Root"])
def root():
    return {
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "online",
        "documentation": f"{settings.API_V1_STR}/docs",
        "health_check": f"{settings.API_V1_STR}/health"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
