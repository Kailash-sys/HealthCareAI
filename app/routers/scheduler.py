import secrets
from fastapi import APIRouter, Header, HTTPException, Query, status

from app.core.config import SCHEDULER_SECRET
from app.services.scheduler_service import run_scheduler_cycle

router = APIRouter(
    prefix="/scheduler",
    tags=["Reminder Scheduler"],
)


@router.post("/run", status_code=status.HTTP_200_OK)
def run_reminder_scheduler_cycle(
    x_scheduler_secret: str | None = Header(default=None, alias="X-Scheduler-Secret"),
    grace_minutes: int | None = Query(default=None, ge=1, le=240),
):
    """
    Secured endpoint for external cron/managed scheduler triggers.
    Requires `X-Scheduler-Secret` matching `SCHEDULER_SECRET`.
    """
    if not SCHEDULER_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SCHEDULER_SECRET is not configured.",
        )
    if not x_scheduler_secret or not secrets.compare_digest(x_scheduler_secret, SCHEDULER_SECRET):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid scheduler secret.",
        )

    try:
        stats = run_scheduler_cycle(grace_minutes=grace_minutes)
        return {"success": True, "stats": stats}
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
