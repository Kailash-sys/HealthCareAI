"""
Medicine Reminder & Dose Tracking Service (Phase 2).

Supports Patient self-management and Caregiver management when explicitly authorized
(`permission_status == 'approved'` and `can_manage_reminders == True`).
Doctors have no reminder editing access in Phase 2.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time as dt_time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status

from app.core.security import AuthenticatedUser
from app.database.connection import get_supabase
from app.schemas.reminders import (
    DoseRecordRequest,
    ReminderCreateRequest,
    ReminderUpdateRequest,
)
from app.services.relationship_service import utc_now_iso, verify_caregiver_consent

logger = logging.getLogger(__name__)

REMINDERS_TABLE = "medicine_reminders"
DOSE_LOGS_TABLE = "medication_dose_logs"
PRESCRIPTIONS_TABLE = "prescriptions"


def resolve_authorized_patient_id(
    supabase: Any,
    current_user: AuthenticatedUser,
    requested_patient_id: str | None = None,
) -> str:
    """
    Determine and authorize the target patient_id.
    Never trusts client-supplied patient_id without backend verification.
    """
    if current_user.role == "patient":
        if requested_patient_id and requested_patient_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only access or manage their own reminders.",
            )
        return current_user.id

    if current_user.role == "caregiver":
        if not requested_patient_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Caregivers must specify patient_id.",
            )
        rel = verify_caregiver_consent(
            supabase=supabase,
            caregiver_id=current_user.id,
            patient_id=requested_patient_id,
        )
        if rel.get("can_manage_reminders") is False:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your caregiver relationship does not include reminder management permission.",
            )
        return requested_patient_id

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access restricted to patients and authorized caregivers.",
    )


def _authorize_reminder_access(
    supabase: Any,
    current_user: AuthenticatedUser,
    reminder_id: str,
) -> dict[str, Any]:
    """Fetch a reminder and verify the caller is authorized for its patient_id."""
    res = (
        supabase.table(REMINDERS_TABLE)
        .select("*")
        .eq("id", reminder_id)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    reminder = res.data[0]
    resolve_authorized_patient_id(
        supabase=supabase,
        current_user=current_user,
        requested_patient_id=str(reminder["patient_id"]),
    )
    return reminder


def _validate_prescription_link(
    supabase: Any,
    patient_id: str,
    prescription_id: str,
) -> dict[str, Any]:
    res = (
        supabase.table(PRESCRIPTIONS_TABLE)
        .select("*")
        .eq("id", prescription_id)
        .eq("user_id", patient_id)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated prescription not found for this patient.",
        )
    return res.data[0]


def get_prescription_candidates(
    current_user: AuthenticatedUser,
    prescription_id: str,
    requested_patient_id: str | None = None,
) -> dict[str, Any]:
    """Return unedited OCR-extracted medicines from a saved prescription for reminder confirmation."""
    supabase = get_supabase(access_token=current_user.access_token)
    patient_id = resolve_authorized_patient_id(supabase, current_user, requested_patient_id)
    rx = _validate_prescription_link(supabase, patient_id, prescription_id)

    candidates: list[dict[str, Any]] = []
    for idx, med in enumerate(rx.get("medicines") or []):
        dosage_parts = [
            str(med.get("dosage") or "").strip(),
            str(med.get("frequency") or "").strip(),
            str(med.get("duration") or "").strip(),
        ]
        prescribed_dose = " | ".join(p for p in dosage_parts if p and p.upper() != "UNCLEAR") or None
        ver_status = str(med.get("verification_status") or "pending_verification")
        candidates.append({
            "medicine_index": idx,
            "medicine_name": str(med.get("medicine_name") or "").strip(),
            "strength": med.get("extracted_strength"),
            "dosage_form": med.get("extracted_dosage_form"),
            "prescribed_dose": prescribed_dose,
            "instructions": med.get("instructions") if str(med.get("instructions") or "").upper() != "UNCLEAR" else None,
            "is_unclear": bool(med.get("is_unclear", False)),
            "verification_status": ver_status,
            "can_prefill": ver_status == "verified",
        })

    return {
        "prescription_id": str(rx["id"]),
        "patient_id": patient_id,
        "doctor_name": str(rx.get("doctor_name") or ""),
        "candidates": candidates,
        "note": "Review and confirm details before creating a reminder.",
    }


def create_reminder(
    current_user: AuthenticatedUser,
    payload: ReminderCreateRequest,
) -> dict[str, Any]:
    supabase = get_supabase(access_token=current_user.access_token)
    patient_id = resolve_authorized_patient_id(supabase, current_user, payload.patient_id)

    if payload.prescription_id:
        rx = _validate_prescription_link(supabase, patient_id, payload.prescription_id)
        rx_meds = rx.get("medicines") or []
        target_name = " ".join(payload.medicine_name.lower().split())
        matching_verified = any(
            str(m.get("verification_status") or "pending_verification") == "verified"
            and " ".join(str(m.get("medicine_name") or "").lower().split()) == target_name
            for m in rx_meds
        )
        if not matching_verified:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Only patient-verified prescription medicines can be used to create "
                    "prescription-linked reminders. Please verify the medicine first."
                ),
            )

    insert_data = {
        "patient_id": patient_id,
        "prescription_id": payload.prescription_id,
        "medicine_name": payload.medicine_name,
        "active_ingredient": payload.active_ingredient,
        "strength": payload.strength,
        "dosage_form": payload.dosage_form,
        "prescribed_dose": payload.prescribed_dose,
        "instructions": payload.instructions,
        "frequency": payload.frequency,
        "scheduled_times": payload.scheduled_times,
        "start_date": payload.start_date.isoformat(),
        "end_date": payload.end_date.isoformat() if payload.end_date else None,
        "timezone": payload.timezone,
        "status": "active",
        "created_by": current_user.id,
    }
    res = supabase.table(REMINDERS_TABLE).insert(insert_data).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Unable to create medicine reminder.")
    return res.data[0]


def list_reminders(
    current_user: AuthenticatedUser,
    requested_patient_id: str | None = None,
    status_filter: str | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    supabase = get_supabase(access_token=current_user.access_token)
    patient_id = resolve_authorized_patient_id(supabase, current_user, requested_patient_id)

    query = (
        supabase.table(REMINDERS_TABLE)
        .select("*")
        .eq("patient_id", patient_id)
        .neq("status", "deleted")
        .order("created_at", desc=True)
    )
    if status_filter:
        query = query.eq("status", status_filter)
    res = query.execute()
    return patient_id, (res.data or [])


def get_reminder_by_id(
    current_user: AuthenticatedUser,
    reminder_id: str,
) -> dict[str, Any]:
    supabase = get_supabase(access_token=current_user.access_token)
    reminder = _authorize_reminder_access(supabase, current_user, reminder_id)
    if reminder.get("status") == "deleted":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    return reminder


def update_reminder(
    current_user: AuthenticatedUser,
    reminder_id: str,
    payload: ReminderUpdateRequest,
) -> dict[str, Any]:
    supabase = get_supabase(access_token=current_user.access_token)
    existing = _authorize_reminder_access(supabase, current_user, reminder_id)
    if existing.get("status") == "deleted":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")

    updates = payload.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one field must be provided for update.",
        )

    effective_start = updates.get("start_date") or date.fromisoformat(str(existing["start_date"]))
    effective_end = updates.get("end_date") if "end_date" in updates else (
        date.fromisoformat(str(existing["end_date"])) if existing.get("end_date") else None
    )
    if effective_end is not None and effective_end < effective_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="end_date cannot be earlier than start_date.",
        )

    if "start_date" in updates and isinstance(updates["start_date"], date):
        updates["start_date"] = updates["start_date"].isoformat()
    if "end_date" in updates and isinstance(updates["end_date"], date):
        updates["end_date"] = updates["end_date"].isoformat()

    res = (
        supabase.table(REMINDERS_TABLE)
        .update(updates)
        .eq("id", reminder_id)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=500, detail="Unable to update reminder.")
    return res.data[0]


def set_reminder_status(
    current_user: AuthenticatedUser,
    reminder_id: str,
    target_status: str,
) -> dict[str, Any]:
    supabase = get_supabase(access_token=current_user.access_token)
    existing = _authorize_reminder_access(supabase, current_user, reminder_id)
    current_status = existing.get("status")

    if current_status == "deleted":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    if current_status == "completed" and target_status in ("paused", "active"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot pause or resume a completed reminder.",
        )

    res = (
        supabase.table(REMINDERS_TABLE)
        .update({"status": target_status})
        .eq("id", reminder_id)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=500, detail="Unable to update reminder status.")
    return res.data[0]


def _normalize_scheduled_at_utc(scheduled_at: datetime, reminder_tz: str) -> str:
    tz = ZoneInfo(reminder_tz)
    if scheduled_at.tzinfo is None:
        localized = scheduled_at.replace(tzinfo=tz)
    else:
        localized = scheduled_at
    return localized.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def _parse_iso_utc(dt_str: str) -> datetime:
    parsed = datetime.fromisoformat(str(dt_str).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).replace(microsecond=0)


def record_dose_status(
    current_user: AuthenticatedUser,
    reminder_id: str,
    payload: DoseRecordRequest,
) -> dict[str, Any]:
    supabase = get_supabase(access_token=current_user.access_token)
    reminder = _authorize_reminder_access(supabase, current_user, reminder_id)
    rem_status = reminder.get("status")

    if rem_status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot record a dose for a reminder with status '{rem_status}'.",
        )

    scheduled_utc_iso = _normalize_scheduled_at_utc(
        payload.scheduled_at,
        str(reminder.get("timezone") or "UTC"),
    )

    existing_logs = (
        supabase.table(DOSE_LOGS_TABLE)
        .select("*")
        .eq("reminder_id", reminder_id)
        .eq("scheduled_at", scheduled_utc_iso)
        .limit(1)
        .execute()
    ).data or []

    if existing_logs:
        existing = existing_logs[0]
        if existing.get("status") in ("taken", "skipped"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Dose for this scheduled occurrence is already recorded as '{existing['status']}'.",
            )
        updated = (
            supabase.table(DOSE_LOGS_TABLE)
            .update({
                "status": payload.status,
                "recorded_at": utc_now_iso(),
                "recorded_by": current_user.id,
                "notes": payload.notes,
            })
            .eq("id", existing["id"])
            .execute()
        )
        return updated.data[0]

    inserted = (
        supabase.table(DOSE_LOGS_TABLE)
        .insert({
            "reminder_id": reminder_id,
            "patient_id": reminder["patient_id"],
            "medicine_name_snapshot": reminder.get("medicine_name") or "",
            "scheduled_at": scheduled_utc_iso,
            "status": payload.status,
            "recorded_at": utc_now_iso(),
            "recorded_by": current_user.id,
            "notes": payload.notes,
        })
        .execute()
    )
    if not inserted.data:
        raise HTTPException(status_code=500, detail="Unable to record dose status.")
    return inserted.data[0]


def get_dose_history(
    current_user: AuthenticatedUser,
    requested_patient_id: str | None = None,
    reminder_id: str | None = None,
    limit: int = 50,
) -> tuple[str, list[dict[str, Any]]]:
    supabase = get_supabase(access_token=current_user.access_token)
    patient_id = resolve_authorized_patient_id(supabase, current_user, requested_patient_id)

    query = (
        supabase.table(DOSE_LOGS_TABLE)
        .select("*")
        .eq("patient_id", patient_id)
        .order("scheduled_at", desc=True)
        .limit(limit)
    )
    if reminder_id:
        query = query.eq("reminder_id", reminder_id)
    res = query.execute()
    return patient_id, (res.data or [])


def _build_schedule_occurrences(
    supabase: Any,
    patient_id: str,
    days_ahead: int = 0,
    only_upcoming: bool = False,
) -> tuple[str, list[dict[str, Any]]]:
    reminders = (
        supabase.table(REMINDERS_TABLE)
        .select("*")
        .eq("patient_id", patient_id)
        .eq("status", "active")
        .execute()
    ).data or []

    dose_logs = (
        supabase.table(DOSE_LOGS_TABLE)
        .select("*")
        .eq("patient_id", patient_id)
        .order("scheduled_at", desc=True)
        .limit(200)
        .execute()
    ).data or []

    log_map: dict[tuple[str, str], dict[str, Any]] = {}
    for log in dose_logs:
        rid = str(log.get("reminder_id") or "")
        if rid and log.get("scheduled_at"):
            iso_key = _parse_iso_utc(log["scheduled_at"]).isoformat()
            log_map[(rid, iso_key)] = log

    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    occurrences: list[dict[str, Any]] = []

    for rem in reminders:
        tz_name = str(rem.get("timezone") or "UTC")
        tz = ZoneInfo(tz_name)
        local_today = now_utc.astimezone(tz).date()
        start_d = date.fromisoformat(str(rem["start_date"]))
        end_d = date.fromisoformat(str(rem["end_date"])) if rem.get("end_date") else None

        for offset in range(days_ahead + 1):
            target_d = local_today + timedelta(days=offset)
            if target_d < start_d:
                continue
            if end_d is not None and target_d > end_d:
                continue

            for t_str in rem.get("scheduled_times") or []:
                hh, mm = map(int, str(t_str).split(":"))
                local_dt = datetime.combine(target_d, dt_time(hh, mm), tzinfo=tz)
                utc_dt = local_dt.astimezone(timezone.utc).replace(microsecond=0)
                if only_upcoming and utc_dt < now_utc:
                    continue

                utc_iso = utc_dt.isoformat()
                matched_log = log_map.get((str(rem["id"]), utc_iso))
                occ_status = matched_log["status"] if matched_log else "pending"
                if only_upcoming and occ_status in ("taken", "skipped"):
                    continue

                occurrences.append({
                    "reminder_id": str(rem["id"]),
                    "patient_id": patient_id,
                    "medicine_name": rem["medicine_name"],
                    "strength": rem.get("strength"),
                    "dosage_form": rem.get("dosage_form"),
                    "prescribed_dose": rem.get("prescribed_dose"),
                    "instructions": rem.get("instructions"),
                    "scheduled_at": utc_iso,
                    "local_time": local_dt.isoformat(),
                    "timezone": tz_name,
                    "status": occ_status,
                    "dose_log_id": str(matched_log["id"]) if matched_log else None,
                    "recorded_at": matched_log.get("recorded_at") if matched_log else None,
                })

    occurrences.sort(key=lambda x: x["scheduled_at"])
    date_label = f"today" if days_ahead == 0 else f"next_{days_ahead}_days"
    return date_label, occurrences


def get_todays_schedule(
    current_user: AuthenticatedUser,
    requested_patient_id: str | None = None,
) -> tuple[str, str, list[dict[str, Any]]]:
    supabase = get_supabase(access_token=current_user.access_token)
    patient_id = resolve_authorized_patient_id(supabase, current_user, requested_patient_id)
    label, occs = _build_schedule_occurrences(supabase, patient_id, days_ahead=0, only_upcoming=False)
    return patient_id, label, occs


def get_upcoming_schedule(
    current_user: AuthenticatedUser,
    requested_patient_id: str | None = None,
    days: int = 7,
) -> tuple[str, str, list[dict[str, Any]]]:
    supabase = get_supabase(access_token=current_user.access_token)
    patient_id = resolve_authorized_patient_id(supabase, current_user, requested_patient_id)
    label, occs = _build_schedule_occurrences(supabase, patient_id, days_ahead=days, only_upcoming=True)
    return patient_id, label, occs
