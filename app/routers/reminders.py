from fastapi import APIRouter, Depends, Query, status

from app.core.security import AuthenticatedUser, require_roles
from app.schemas.reminders import (
    DoseHistoryResponse,
    DoseRecordRequest,
    DoseRecordResponse,
    PrescriptionCandidatesResponse,
    ReminderCreateRequest,
    ReminderListResponse,
    ReminderSingleResponse,
    ReminderUpdateRequest,
    ScheduleResponse,
)
from app.services import reminder_service

router = APIRouter(
    prefix="/reminders",
    tags=["Medicine Reminders"],
)


@router.get(
    "/from-prescription/{prescription_id}",
    response_model=PrescriptionCandidatesResponse,
    status_code=status.HTTP_200_OK,
)
def get_reminder_candidates_from_prescription(
    prescription_id: str,
    patient_id: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """Extract candidate medicines from a saved prescription for user-confirmed reminder setup."""
    return reminder_service.get_prescription_candidates(
        current_user=current_user,
        prescription_id=prescription_id,
        requested_patient_id=patient_id,
    )


@router.post(
    "",
    response_model=ReminderSingleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_medicine_reminder(
    payload: ReminderCreateRequest,
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """Create a medicine reminder for the patient (or an authorized linked patient for caregivers)."""
    reminder = reminder_service.create_reminder(current_user=current_user, payload=payload)
    return {"message": "Medicine reminder created successfully", "reminder": reminder}


@router.get(
    "",
    response_model=ReminderListResponse,
    status_code=status.HTTP_200_OK,
)
def list_medicine_reminders(
    patient_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """List reminders for the authenticated patient (or authorized linked patient)."""
    pid, reminders = reminder_service.list_reminders(
        current_user=current_user,
        requested_patient_id=patient_id,
        status_filter=status_filter,
    )
    return {"patient_id": pid, "reminders": reminders}


@router.get(
    "/schedule/today",
    response_model=ScheduleResponse,
    status_code=status.HTTP_200_OK,
)
def get_todays_medicine_schedule(
    patient_id: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """View today's scheduled medicine occurrences in each reminder's local timezone."""
    pid, label, occs = reminder_service.get_todays_schedule(
        current_user=current_user,
        requested_patient_id=patient_id,
    )
    return {"patient_id": pid, "date_range": label, "occurrences": occs}


@router.get(
    "/schedule/upcoming",
    response_model=ScheduleResponse,
    status_code=status.HTTP_200_OK,
)
def get_upcoming_medicine_schedule(
    patient_id: str | None = Query(default=None),
    days: int = Query(default=7, ge=1, le=30),
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """View upcoming pending scheduled doses over the next N days."""
    pid, label, occs = reminder_service.get_upcoming_schedule(
        current_user=current_user,
        requested_patient_id=patient_id,
        days=days,
    )
    return {"patient_id": pid, "date_range": label, "occurrences": occs}


@router.get(
    "/doses/history",
    response_model=DoseHistoryResponse,
    status_code=status.HTTP_200_OK,
)
def get_medication_dose_history(
    patient_id: str | None = Query(default=None),
    reminder_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """View historical medication dose logs (preserved even when reminders are paused or deleted)."""
    pid, logs = reminder_service.get_dose_history(
        current_user=current_user,
        requested_patient_id=patient_id,
        reminder_id=reminder_id,
        limit=limit,
    )
    return {"patient_id": pid, "dose_logs": logs}


@router.get(
    "/{reminder_id}",
    response_model=ReminderSingleResponse,
    status_code=status.HTTP_200_OK,
)
def get_medicine_reminder(
    reminder_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """View a single medicine reminder."""
    reminder = reminder_service.get_reminder_by_id(current_user=current_user, reminder_id=reminder_id)
    return {"message": "Medicine reminder retrieved successfully", "reminder": reminder}


@router.put(
    "/{reminder_id}",
    response_model=ReminderSingleResponse,
    status_code=status.HTTP_200_OK,
)
def update_medicine_reminder(
    reminder_id: str,
    payload: ReminderUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """Update medicine reminder details."""
    reminder = reminder_service.update_reminder(
        current_user=current_user,
        reminder_id=reminder_id,
        payload=payload,
    )
    return {"message": "Medicine reminder updated successfully", "reminder": reminder}


@router.patch(
    "/{reminder_id}/pause",
    response_model=ReminderSingleResponse,
    status_code=status.HTTP_200_OK,
)
def pause_medicine_reminder(
    reminder_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """Pause an active medicine reminder (historical dose logs are preserved)."""
    reminder = reminder_service.set_reminder_status(
        current_user=current_user,
        reminder_id=reminder_id,
        target_status="paused",
    )
    return {"message": "Medicine reminder paused", "reminder": reminder}


@router.patch(
    "/{reminder_id}/resume",
    response_model=ReminderSingleResponse,
    status_code=status.HTTP_200_OK,
)
def resume_medicine_reminder(
    reminder_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """Resume a paused medicine reminder."""
    reminder = reminder_service.set_reminder_status(
        current_user=current_user,
        reminder_id=reminder_id,
        target_status="active",
    )
    return {"message": "Medicine reminder resumed", "reminder": reminder}


@router.delete(
    "/{reminder_id}",
    response_model=ReminderSingleResponse,
    status_code=status.HTTP_200_OK,
)
def deactivate_medicine_reminder(
    reminder_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """Deactivate (soft-delete) a reminder while preserving historical dose logs."""
    reminder = reminder_service.set_reminder_status(
        current_user=current_user,
        reminder_id=reminder_id,
        target_status="deleted",
    )
    return {"message": "Medicine reminder deactivated", "reminder": reminder}


@router.post(
    "/{reminder_id}/doses",
    response_model=DoseRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_medication_dose(
    reminder_id: str,
    payload: DoseRecordRequest,
    current_user: AuthenticatedUser = Depends(require_roles("patient", "caregiver")),
):
    """Mark a scheduled dose occurrence as 'taken' or 'skipped'."""
    dose_log = reminder_service.record_dose_status(
        current_user=current_user,
        reminder_id=reminder_id,
        payload=payload,
    )
    return {"message": f"Dose marked as {payload.status}", "dose_log": dose_log}
