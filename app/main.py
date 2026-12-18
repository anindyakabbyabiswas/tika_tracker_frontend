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
from app.routers import assistant, auth, consents, doses, me, persons, registration, relationships, scans

log = logging.getLogger("tika")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    engine().dispose()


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
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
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
