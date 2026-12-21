"""Tika Tracker API. OpenAPI docs at /docs (demo mode only).

Endpoints are plain `def`: the database driver is synchronous psycopg, so FastAPI runs them in its thread pool
and the event loop is never blocked."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal, engine
from app.routers import (admin, admin_billing, admin_campaigns, admin_catalogue, admin_demo, admin_pricing, agency, appointments, history, clinic_offers, clinic_stock, assistant, auth, billing,
                         catalogue, clinic, clinic_directory, clinic_patients, consents, documents, doses, employer, me, notifications, persons,
                         rabies, registration, relationships, reminders, scans, share_requests, vaccine_plan)

log = logging.getLogger("tika")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    scheduler = None
    if settings.run_scheduler:
        # FR-REM-01..04: the reminder cycle runs inside the API process (no Celery/Redis, CLAUDE.md).
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler(timezone="UTC")
        scheduler.add_job(_reminder_job, "interval", seconds=settings.reminder_interval_seconds, max_instances=1,
                          coalesce=True, id="reminders")
        scheduler.start()
    yield
    if scheduler:
        scheduler.shutdown(wait=False)
    engine().dispose()


def _reminder_job() -> None:
    from app.db import SessionLocal
    from app.services.reminders import run_cycle
    try:
        with SessionLocal() as db:
            sent = run_cycle(db)
            db.commit()
            if sent:
                log.info("reminder cycle sent %d", sent)
    except Exception as e:  # noqa: BLE001 - the job must keep running; type only, no record data
        log.error("reminder cycle failed: %s", type(e).__name__)
    try:   # FR-BIL-13: grants and trials past their end date fall back (never touches safety features)
        from app.services.billing import expire
        with SessionLocal() as db:
            n = expire(db)
            db.commit()
            if n:
                log.info("plans ended: %d", n)
    except Exception as e:  # noqa: BLE001
        log.error("plan expiry failed: %s", type(e).__name__)


app = FastAPI(
    title="Tika Tracker API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.demo_mode else None,
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=False,  # bearer tokens, no cookies
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    # Log the type and path only: exception text can contain record data.
    log.error("Unhandled %s on %s %s", type(exc).__name__, request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


app.include_router(auth.router)
app.include_router(me.router)
app.include_router(persons.router)
app.include_router(registration.router)
app.include_router(relationships.router)
app.include_router(consents.router)
app.include_router(scans.router)
app.include_router(doses.router)
app.include_router(assistant.router)
app.include_router(rabies.router)
app.include_router(clinic.router)
app.include_router(agency.router)
app.include_router(clinic_patients.router)
app.include_router(employer.router)
app.include_router(share_requests.router)
app.include_router(admin_campaigns.router)
app.include_router(reminders.router)
app.include_router(admin.router)
app.include_router(admin_billing.router)
app.include_router(admin_demo.router)
app.include_router(billing.router)
app.include_router(catalogue.router)
app.include_router(vaccine_plan.router)
app.include_router(documents.router)
app.include_router(clinic_directory.router)
app.include_router(notifications.router)
app.include_router(admin_pricing.router)
app.include_router(admin_catalogue.router)
app.include_router(clinic_offers.router)
app.include_router(clinic_stock.router)
app.include_router(appointments.router)
app.include_router(history.router)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/ready")
def ready():
    try:
        with SessionLocal() as db:
            db.execute(text("select 1"))
        return {"status": "ready", "database": "connected"}
    except Exception:
        return JSONResponse(status_code=503, content={"status": "not ready"})
