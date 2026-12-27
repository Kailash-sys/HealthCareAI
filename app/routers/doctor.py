import logging
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, require_roles
from app.database.connection import get_supabase
from app.schemas.relationships import (
    DoctorAccessRequestCreate,
    RelationshipActionResponse,
)
from app.services.relationship_service import (
    lookup_account_by_email,
    verify_doctor_consent,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/doctor",
    tags=["Doctor Portal"],
)


@router.get("/patients", status_code=status.HTTP_200_OK)
def list_authorized_patients(
    current_user: AuthenticatedUser = Depends(require_roles("doctor")),
):
    """List patients who have granted active ('approved') access to this doctor."""
    supabase = get_supabase(access_token=current_user.access_token)
    try:
        rels = (
            supabase.table("doctor_patient_relationships")
            .select("*")
            .eq("doctor_id", current_user.id)
            .order("created_at", desc=True)
            .execute()
        ).data or []

        approved_ids = [r["patient_id"] for r in rels if r.get("access_status") == "approved"]
        profiles_by_id: dict[str, dict] = {}
        if approved_ids:
            prof_rows = (
                supabase.table("profiles")
                .select("id, full_name, email, phone, age, gender, address")
                .in_("id", approved_ids)
                .execute()
            ).data or []
            profiles_by_id = {str(p["id"]): p for p in prof_rows}

        patients = []
        for r in rels:
            pid = str(r["patient_id"])
            if r.get("access_status") == "approved":
                patients.append({
                    "relationship_id": r.get("id"),
                    "patient_id": pid,
                    "access_status": r.get("access_status"),
                    "consent_granted_at": r.get("consent_granted_at"),
                    "profile": profiles_by_id.get(pid, {"id": pid}),
                })

        pending_requests = [
            {
                "relationship_id": r.get("id"),
                "patient_id": r.get("patient_id"),
                "access_status": r.get("access_status"),
                "created_at": r.get("created_at"),
            }
            for r in rels
            if r.get("access_status") == "pending"
        ]
        return {"patients": patients, "pending_requests": pending_requests}
    except Exception:
        logger.exception("Error listing authorized patients for doctor %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve authorized patients.",
        )


@router.post("/requests", response_model=RelationshipActionResponse, status_code=status.HTTP_201_CREATED)
def request_patient_access(
    payload: DoctorAccessRequestCreate,
    current_user: AuthenticatedUser = Depends(require_roles("doctor")),
):
    """Submit a pending doctor access request to a patient by email."""
    supabase = get_supabase(access_token=current_user.access_token)
    patient = lookup_account_by_email(
        supabase=supabase,
        email=str(payload.patient_email),
        expected_role="patient",
        current_user_id=current_user.id,
    )
    patient_id = str(patient["id"])

    existing = (
        supabase.table("doctor_patient_relationships")
        .select("*")
        .eq("doctor_id", current_user.id)
        .eq("patient_id", patient_id)
        .limit(1)
        .execute()
    ).data or []
    if existing:
        return RelationshipActionResponse(
            message=f"Relationship already exists with status '{existing[0].get('access_status')}'.",
            relationship=existing[0],
        )

    inserted = (
        supabase.table("doctor_patient_relationships")
        .insert({
            "patient_id": patient_id,
            "doctor_id": current_user.id,
            "access_status": "pending",
        })
        .execute()
    )
    if not inserted.data:
        raise HTTPException(status_code=500, detail="Unable to create access request.")

    return RelationshipActionResponse(
        message="Access request sent. Waiting for patient approval.",
        relationship=inserted.data[0],
    )


@router.get("/patients/{patient_id}/records", status_code=status.HTTP_200_OK)
def get_authorized_patient_records(
    patient_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("doctor")),
):
    """
    View permitted profile, emergency contacts, prescriptions, and safety reports
    for a patient who has granted active doctor access.
    """
    supabase = get_supabase(access_token=current_user.access_token)
    rel = verify_doctor_consent(supabase=supabase, doctor_id=current_user.id, patient_id=patient_id)

    profile_res = (
        supabase.table("profiles")
        .select("id, full_name, email, phone, age, gender, address")
        .eq("id", patient_id)
        .limit(1)
        .execute()
    )
    contacts_res = (
        supabase.table("emergency_contacts")
        .select("*")
        .eq("patient_id", patient_id)
        .execute()
    )
    prescriptions_res = (
        supabase.table("prescriptions")
        .select("id, filename, doctor_name, medicines, other_instructions, created_at")
        .eq("user_id", patient_id)
        .order("created_at", desc=True)
        .limit(10)
        .execute()
    )
    reports_res = (
        supabase.table("medicine_safety_reports")
        .select("id, input_mode, medicines, interactions, created_at")
        .eq("user_id", patient_id)
        .order("created_at", desc=True)
        .limit(10)
        .execute()
    )

    return {
        "relationship": rel,
        "profile": profile_res.data[0] if profile_res.data else None,
        "emergency_contacts": contacts_res.data or [],
        "prescriptions": prescriptions_res.data or [],
        "safety_reports": reports_res.data or [],
    }
