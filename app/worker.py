"""
Dedicated background worker process for Medicine Reminders & Missed-Dose Detection.

Run with:
    python -m app.worker

Running the scheduler in a dedicated worker process prevents duplicate competing
schedulers when FastAPI is scaled across multiple web workers.
"""

from __future__ import annotations

import logging
import signal
import sys

from apscheduler.schedulers.blocking import BlockingScheduler

from app.core.config import SCHEDULER_INTERVAL_SECONDS
from app.services.scheduler_service import run_scheduler_cycle

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("app.worker")


def _job() -> None:
    try:
        stats = run_scheduler_cycle()
        logger.info("Scheduler cycle completed: %s", stats)
    except Exception:
        logger.exception("Scheduler cycle failed")


def main() -> None:
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        _job,
        "interval",
        seconds=max(15, SCHEDULER_INTERVAL_SECONDS),
        id="medicine_reminder_cycle",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )

    def _shutdown(signum, frame):
        logger.info("Shutting down reminder worker (signal=%s)...", signum)
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    logger.info("Starting HealthcareAI reminder worker (interval=%ss)...", SCHEDULER_INTERVAL_SECONDS)
    _job()  # Run immediately on startup so restarts catch up right away
    scheduler.start()


if __name__ == "__main__":
    main()
