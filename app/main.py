from contextlib import asynccontextmanager
import logging
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import ENABLE_EMBEDDED_SCHEDULER, SCHEDULER_INTERVAL_SECONDS
from app.routers import (
    assistant,
    auth,
    caregiver,
    doctor,
    medicine,
    medicine_knowledge,
    notifications,
    patient,
    prescription,
    reminders,
    scheduler,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.services.fixed_medicine_db import load_fixed_database

    load_fixed_database()
    bg_scheduler = None
    if ENABLE_EMBEDDED_SCHEDULER:
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from app.services.scheduler_service import run_scheduler_cycle

            bg_scheduler = BackgroundScheduler(timezone="UTC")
            bg_scheduler.add_job(
                run_scheduler_cycle,
                "interval",
                seconds=max(15, SCHEDULER_INTERVAL_SECONDS),
                id="embedded_medicine_reminder_cycle",
                max_instances=1,
                coalesce=True,
                replace_existing=True,
            )
            bg_scheduler.start()
            logger.info("Embedded reminder scheduler started (interval=%ss)", SCHEDULER_INTERVAL_SECONDS)
        except Exception as exc:
            logger.warning("Could not start embedded scheduler: %s", type(exc).__name__)
    yield
    if bg_scheduler is not None:
        bg_scheduler.shutdown(wait=False)


app = FastAPI(
    title="Healthcare AI Platform",
    version="1.0.0",
    lifespan=lifespan,
)

_extra_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        *_extra_origins,
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(patient.router)
app.include_router(medicine.router)
app.include_router(prescription.router)
app.include_router(medicine_knowledge.router)
app.include_router(assistant.router)
app.include_router(caregiver.router)
app.include_router(doctor.router)
app.include_router(reminders.router)
app.include_router(notifications.router)
app.include_router(scheduler.router)


@app.get("/")
def home():
    return {
        "message": "Healthcare API is running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }
