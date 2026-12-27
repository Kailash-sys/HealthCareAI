"""
Background Reminder Scheduler, Automatic Missed-Dose Detector, and Caregiver Alert Engine.

Designed to be idempotent across restarts and multiple deployments:
- Dose logs use UNIQUE (reminder_id, scheduled_at)
- Notifications use UNIQUE (dedupe_key)
- Timezone & DST aware via Python zoneinfo.ZoneInfo
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time as dt_time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app.core.config import MISSED_DOSE_GRACE_MINUTES
from app.database.connection import get_supabase_admin
from app.services.notification_service import create_and_deliver_notification

logger = logging.getLogger(__name__)


def _get_user_prefs(supabase_admin: Any, user_id: str, cache: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if user_id in cache:
        return cache[user_id]
    res = (
        supabase_admin.table("notification_preferences")
        .select("*")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    ).data or []
    prefs = res[0] if res else {
        "push_enabled": True,
        "reminder_notifications_enabled": True,
        "missed_dose_alerts_enabled": True,
        "caregiver_alerts_enabled": True,
    }
    cache[user_id] = prefs
    return prefs


def _parse_iso_utc(dt_str: str) -> datetime:
    parsed = datetime.fromisoformat(str(dt_str).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).replace(microsecond=0)


def run_scheduler_cycle(
    supabase_admin: Any | None = None,
    now_utc: datetime | None = None,
    grace_minutes: int | None = None,
) -> dict[str, int]:
    """
    Execute one idempotent scheduler cycle:
    1. Generate pending dose logs & send due medicine reminder notifications.
    2. Detect missed doses after `grace_minutes` (default 30 min) without touching taken/skipped.
    3. Send missed-dose alerts to authorized caregivers with active consent & preferences.
    """
    db = supabase_admin or get_supabase_admin()
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(microsecond=0)
    grace = MISSED_DOSE_GRACE_MINUTES if grace_minutes is None else max(1, int(grace_minutes))
    prefs_cache: dict[str, dict[str, Any]] = {}

    stats = {
        "dose_logs_created": 0,
        "reminder_notifications_created": 0,
        "doses_marked_missed": 0,
        "patient_missed_notifications": 0,
        "caregiver_missed_alerts": 0,
    }

    # ------------------------------------------------------------------
    # 1. Fetch active reminders
    # ------------------------------------------------------------------
    active_reminders = (
        db.table("medicine_reminders")
        .select("*")
        .eq("status", "active")
        .execute()
    ).data or []

    reminders_by_id = {str(r["id"]): r for r in active_reminders}

    for rem in active_reminders:
        rem_id = str(rem["id"])
        patient_id = str(rem["patient_id"])
        tz_name = str(rem.get("timezone") or "UTC")
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = timezone.utc

        local_now = now.astimezone(tz)
        local_today = local_now.date()
        start_d = date.fromisoformat(str(rem["start_date"]))
        end_d = date.fromisoformat(str(rem["end_date"])) if rem.get("end_date") else None

        if local_today < start_d:
            continue
        if end_d is not None and local_today > end_d:
            continue

        for t_str in rem.get("scheduled_times") or []:
            try:
                hh, mm = map(int, str(t_str).split(":"))
            except ValueError:
                continue

            # Combine in patient's local timezone (DST-aware)
            local_sched = datetime.combine(local_today, dt_time(hh, mm), tzinfo=tz)
            sched_utc = local_sched.astimezone(timezone.utc).replace(microsecond=0)

            # Due if scheduled_at <= now < scheduled_at + grace
            if not (sched_utc <= now < sched_utc + timedelta(minutes=grace)):
                continue

            sched_iso = sched_utc.isoformat()
            existing_log = (
                db.table("medication_dose_logs")
                .select("*")
                .eq("reminder_id", rem_id)
                .eq("scheduled_at", sched_iso)
                .limit(1)
                .execute()
            ).data or []

            if existing_log:
                dose_log = existing_log[0]
            else:
                inserted = (
                    db.table("medication_dose_logs")
                    .insert({
                        "reminder_id": rem_id,
                        "patient_id": patient_id,
                        "medicine_name_snapshot": rem.get("medicine_name") or "",
                        "scheduled_at": sched_iso,
                        "status": "pending",
                        "recorded_at": now.isoformat(),
                        "recorded_by": patient_id,
                    })
                    .execute()
                ).data or []
                if not inserted:
                    continue
                dose_log = inserted[0]
                stats["dose_logs_created"] += 1

            # Only send reminder notification if dose is still pending
            if dose_log.get("status") != "pending":
                continue

            prefs = _get_user_prefs(db, patient_id, prefs_cache)
            if not prefs.get("reminder_notifications_enabled", True):
                continue

            time_label = local_sched.strftime("%I:%M %p")
            instr = f" ({rem['instructions']})" if rem.get("instructions") else ""
            title = "Medicine Reminder"
            body = f"Time to take {rem['medicine_name']} at {time_label}{instr}."

            notif = create_and_deliver_notification(
                db,
                user_id=patient_id,
                patient_id=patient_id,
                reminder_id=rem_id,
                dose_log_id=str(dose_log["id"]),
                notification_type="medicine_reminder",
                title=title,
                message=body,
                action_url="/patient/reminders",
                dedupe_key=f"rem:{patient_id}:{dose_log['id']}",
                allow_push=bool(prefs.get("push_enabled", True)),
            )
            if notif:
                stats["reminder_notifications_created"] += 1

    # ------------------------------------------------------------------
    # 2. Automatic Missed-Dose Detection (pending logs past grace period)
    # ------------------------------------------------------------------
    cutoff_utc = (now - timedelta(minutes=grace)).isoformat()
    overdue_logs = (
        db.table("medication_dose_logs")
        .select("*")
        .eq("status", "pending")
        .lte("scheduled_at", cutoff_utc)
        .execute()
    ).data or []

    for log in overdue_logs:
        rem_id = str(log.get("reminder_id") or "")
        rem = reminders_by_id.get(rem_id)
        if not rem:
            # Paused, completed, or deleted reminder -> do not mark as missed
            continue

        tz_name = str(rem.get("timezone") or "UTC")
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = timezone.utc

        sched_utc = _parse_iso_utc(log["scheduled_at"])
        local_sched = sched_utc.astimezone(tz)
        end_d = date.fromisoformat(str(rem["end_date"])) if rem.get("end_date") else None
        if end_d is not None and local_sched.date() > end_d:
            continue

        # Update pending -> missed (never touches taken/skipped)
        updated = (
            db.table("medication_dose_logs")
            .update({
                "status": "missed",
                "missed_detected_at": now.isoformat(),
            })
            .eq("id", log["id"])
            .eq("status", "pending")
            .execute()
        ).data or []
        if not updated:
            continue

        stats["doses_marked_missed"] += 1
        patient_id = str(log["patient_id"])
        med_name = log.get("medicine_name_snapshot") or rem.get("medicine_name") or "your medicine"
        time_label = local_sched.strftime("%I:%M %p")

        # Notify patient (without instructing to double the next dose)
        pat_prefs = _get_user_prefs(db, patient_id, prefs_cache)
        if pat_prefs.get("missed_dose_alerts_enabled", True):
            pat_notif = create_and_deliver_notification(
                db,
                user_id=patient_id,
                patient_id=patient_id,
                reminder_id=rem_id,
                dose_log_id=str(log["id"]),
                notification_type="missed_dose_patient",
                title="Missed Medicine Dose",
                message=(
                    f"You missed your {time_label} dose of {med_name}. "
                    "Do not double your next dose; follow your doctor's instructions."
                ),
                action_url="/patient/reminders",
                dedupe_key=f"missed_pat:{patient_id}:{log['id']}",
                allow_push=bool(pat_prefs.get("push_enabled", True)),
            )
            if pat_notif:
                stats["patient_missed_notifications"] += 1

        # ------------------------------------------------------------------
        # 3. Notify Authorized Caregivers (approved + receive_missed_dose_alerts)
        # ------------------------------------------------------------------
        rels = (
            db.table("caregiver_relationships")
            .select("*")
            .eq("patient_id", patient_id)
            .eq("permission_status", "approved")
            .execute()
        ).data or []

        if not rels:
            continue

        pat_profile_rows = (
            db.table("profiles")
            .select("full_name, email")
            .eq("id", patient_id)
            .limit(1)
            .execute()
        ).data or []
        patient_name = (
            (pat_profile_rows[0].get("full_name") or pat_profile_rows[0].get("email") or "Linked patient")
            if pat_profile_rows
            else "Linked patient"
        )

        for rel in rels:
            if rel.get("receive_missed_dose_alerts") is False:
                continue
            caregiver_id = str(rel["caregiver_id"])
            cg_prefs = _get_user_prefs(db, caregiver_id, prefs_cache)
            if not (cg_prefs.get("caregiver_alerts_enabled", True) and cg_prefs.get("missed_dose_alerts_enabled", True)):
                continue

            cg_notif = create_and_deliver_notification(
                db,
                user_id=caregiver_id,
                patient_id=patient_id,
                reminder_id=rem_id,
                dose_log_id=str(log["id"]),
                notification_type="missed_dose_caregiver",
                title="Caregiver Missed-Dose Alert",
                message=f"{patient_name} missed their {time_label} dose of {med_name}.",
                action_url="/caregiver",
                dedupe_key=f"missed_cg:{caregiver_id}:{log['id']}",
                allow_push=bool(cg_prefs.get("push_enabled", True)),
            )
            if cg_notif:
                stats["caregiver_missed_alerts"] += 1

    return stats
