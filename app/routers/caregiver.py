import logging
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, require_roles
from app.database.connection import get_supabase
from app.schemas.relationships import (
    CaregiverAccessRequestCreate,
    RelationshipActionResponse,
)
from app.services.relationship_service import (
    lookup_account_by_email,
    verify_caregiver_consent,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/caregiver",
    tags=["Caregiver Portal"],
)


@router.get("/patients", status_code=status.HTTP_200_OK)
def list_authorized_patients(
    current_user: AuthenticatedUser = Depends(require_roles("caregiver")),
):
    """List patients who have granted active ('approved') consent to this caregiver."""
    supabase = get_supabase(access_token=current_user.access_token)
    try:
        rels = (
            supabase.table("caregiver_relationships")
            .select("*")
            .eq("caregiver_id", current_user.id)
            .order("created_at", desc=True)
            .execute()
        ).data or []

        approved_ids = [r["patient_id"] for r in rels if r.get("permission_status") == "approved"]
        profiles_by_id: dict[str, dict] = {}
        if approved_ids:
            prof_rows = (
                supabase.table("profiles")
                .select("id, full_name, email, phone, age, gender")
                .in_("id", approved_ids)
                .execute()
            ).data or []
            profiles_by_id = {str(p["id"]): p for p in prof_rows}

        patients = []
        for r in rels:
            pid = str(r["patient_id"])
            if r.get("permission_status") == "approved":
                patients.append({
                    "relationship_id": r.get("id"),
                    "patient_id": pid,
                    "relationship": r.get("relationship", "Family"),
                    "permission_status": r.get("permission_status"),
                    "consent_granted_at": r.get("consent_granted_at"),
                    "profile": profiles_by_id.get(pid, {"id": pid}),
                })

        pending_requests = [
            {
                "relationship_id": r.get("id"),
                "patient_id": r.get("patient_id"),
                "relationship": r.get("relationship", "Family"),
                "permission_status": r.get("permission_status"),
                "created_at": r.get("created_at"),
            }
            for r in rels
            if r.get("permission_status") == "pending"
        ]
        return {"patients": patients, "pending_requests": pending_requests}
    except Exception:
        logger.exception("Error listing authorized patients for caregiver %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve authorized patients.",
        )


@router.post("/requests", response_model=RelationshipActionResponse, status_code=status.HTTP_201_CREATED)
def request_patient_access(
    payload: CaregiverAccessRequestCreate,
    current_user: AuthenticatedUser = Depends(require_roles("caregiver")),
):
    """Submit a pending caregiver access request to a patient by email."""
    supabase = get_supabase(access_token=current_user.access_token)
    patient = lookup_account_by_email(
        supabase=supabase,
        email=str(payload.patient_email),
        expected_role="patient",
        current_user_id=current_user.id,
    )
    patient_id = str(patient["id"])

    existing = (
        supabase.table("caregiver_relationships")
        .select("*")
        .eq("caregiver_id", current_user.id)
        .eq("patient_id", patient_id)
        .limit(1)
        .execute()
    ).data or []
    if existing:
        return RelationshipActionResponse(
            message=f"Relationship already exists with status '{existing[0].get('permission_status')}'.",
            relationship=existing[0],
        )

    inserted = (
        supabase.table("caregiver_relationships")
        .insert({
            "patient_id": patient_id,
            "caregiver_id": current_user.id,
            "relationship": payload.relationship.strip(),
            "permission_status": "pending",
        })
        .execute()
    )
    if not inserted.data:
        raise HTTPException(status_code=500, detail="Unable to create access request.")

    return RelationshipActionResponse(
        message="Access request sent. Waiting for patient approval.",
        relationship=inserted.data[0],
    )


@router.get("/patients/{patient_id}", status_code=status.HTTP_200_OK)
def get_authorized_patient_overview(
    patient_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("caregiver")),
):
    """
    View permitted profile, emergency contacts, and prescription schedule summaries
    for a patient who has granted active caregiver consent.
    """
    supabase = get_supabase(access_token=current_user.access_token)
    rel = verify_caregiver_consent(supabase=supabase, caregiver_id=current_user.id, patient_id=patient_id)

    profile_res = (
        supabase.table("profiles")
        .select("id, full_name, email, phone, age, gender")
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

    return {
        "relationship": rel,
        "profile": profile_res.data[0] if profile_res.data else None,
        "emergency_contacts": contacts_res.data or [],
        "prescriptions": prescriptions_res.data or [],
    }
