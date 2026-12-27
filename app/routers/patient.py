import logging
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, get_current_user, require_roles
from app.database.connection import get_supabase
from app.schemas.patient import (
    PatientProfileCreate,
    PatientProfileResponse,
    PatientProfileUpdate,
)
from app.schemas.relationships import (
    CaregiverConsentCreate,
    ConsentStatusUpdate,
    DoctorConsentCreate,
    EmergencyContactCreate,
    RelationshipActionResponse,
)
from app.services.relationship_service import lookup_account_by_email, utc_now_iso

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/patient",
    tags=["Patient Profile"],
)

PROFILES_TABLE = "profiles"


@router.post(
    "/profile",
    response_model=PatientProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_patient_profile(
    payload: PatientProfileCreate,
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """Create a profile for the currently authenticated patient."""
    supabase = get_supabase(access_token=current_user.access_token)

    try:
        # Prevent duplicate profiles for the same user
        existing = (
            supabase.table(PROFILES_TABLE)
            .select("id")
            .eq("id", current_user.id)
            .limit(1)
            .execute()
        )
        if existing.data:
            # If an account row was auto-created at signup with blank age/gender, update it
            updated = (
                supabase.table(PROFILES_TABLE)
                .update(payload.model_dump())
                .eq("id", current_user.id)
                .execute()
            )
            if updated.data:
                return {
                    "message": "Patient profile saved successfully",
                    "profile": updated.data[0],
                }
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Patient profile already exists",
            )

        # Always derive `id` and `role` from the verified Supabase user, never from request body
        profile_data = {
            "id": current_user.id,
            "email": current_user.email,
            "role": "patient",
            **payload.model_dump(),
        }

        created = (
            supabase.table(PROFILES_TABLE)
            .insert(profile_data)
            .execute()
        )

        if not created.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create patient profile",
            )

        return {
            "message": "Patient profile created successfully",
            "profile": created.data[0],
        }

    except HTTPException:
        raise
    except Exception as exc:
        # Handle race-condition duplicate primary key (Postgres 23505)
        if getattr(exc, "code", None) == "23505" or "duplicate key" in str(exc).lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Patient profile already exists",
            )
        logger.exception("Error creating patient profile for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create patient profile",
        )


@router.get(
    "/profile",
    response_model=PatientProfileResponse,
    status_code=status.HTTP_200_OK,
)
def get_patient_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Retrieve the profile belonging to the currently authenticated patient."""
    supabase = get_supabase(access_token=current_user.access_token)

    try:
        result = (
            supabase.table(PROFILES_TABLE)
            .select("*")
            .eq("id", current_user.id)
            .limit(1)
            .execute()
        )

        if not result.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient profile not found",
            )

        return {
            "message": "Patient profile retrieved successfully",
            "profile": result.data[0],
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error retrieving patient profile for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve patient profile",
        )


@router.put(
    "/profile",
    response_model=PatientProfileResponse,
    status_code=status.HTTP_200_OK,
)
def update_patient_profile(
    payload: PatientProfileUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Update the profile belonging to the currently authenticated patient."""
    update_fields = payload.model_dump(exclude_none=True)
    if not update_fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one field must be provided for update",
        )

    supabase = get_supabase(access_token=current_user.access_token)

    try:
        updated = (
            supabase.table(PROFILES_TABLE)
            .update(update_fields)
            .eq("id", current_user.id)
            .execute()
        )

        if not updated.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient profile not found",
            )

        return {
            "message": "Patient profile updated successfully",
            "profile": updated.data[0],
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error updating patient profile for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update patient profile",
        )


# ---------------------------------------------------------------------------
# Emergency Contacts (Patient-managed)
# ---------------------------------------------------------------------------


@router.get("/emergency-contacts", status_code=status.HTTP_200_OK)
def list_emergency_contacts(
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """List emergency contacts belonging to the authenticated patient."""
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table("emergency_contacts")
        .select("*")
        .eq("patient_id", current_user.id)
        .order("created_at", desc=True)
        .execute()
    )
    return {"contacts": res.data or []}


@router.post("/emergency-contacts", status_code=status.HTTP_201_CREATED)
def create_emergency_contact(
    payload: EmergencyContactCreate,
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """Add an emergency contact for the authenticated patient."""
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table("emergency_contacts")
        .insert({
            "patient_id": current_user.id,
            "contact_name": payload.contact_name.strip(),
            "phone": payload.phone.strip(),
            "relationship": payload.relationship.strip(),
        })
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=500, detail="Unable to save emergency contact.")
    return {"message": "Emergency contact added", "contact": res.data[0]}


@router.delete("/emergency-contacts/{contact_id}", status_code=status.HTTP_200_OK)
def delete_emergency_contact(
    contact_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """Delete an emergency contact belonging to the authenticated patient."""
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table("emergency_contacts")
        .delete()
        .eq("id", contact_id)
        .eq("patient_id", current_user.id)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=404, detail="Emergency contact not found")
    return {"message": "Emergency contact removed"}


# ---------------------------------------------------------------------------
# Caregiver Consent Management (Patient approves/revokes caregivers)
# ---------------------------------------------------------------------------


@router.get("/caregivers", status_code=status.HTTP_200_OK)
def list_my_caregivers(
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """List caregiver relationships (pending, approved, revoked) for the patient."""
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table("caregiver_relationships")
        .select("*")
        .eq("patient_id", current_user.id)
        .order("created_at", desc=True)
        .execute()
    )
    return {"relationships": res.data or []}


@router.post("/caregivers/consent", response_model=RelationshipActionResponse, status_code=status.HTTP_201_CREATED)
def grant_caregiver_consent(
    payload: CaregiverConsentCreate,
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """Grant caregiver access by caregiver email (creates or approves relationship)."""
    supabase = get_supabase(access_token=current_user.access_token)
    caregiver = lookup_account_by_email(
        supabase=supabase,
        email=str(payload.caregiver_email),
        expected_role="caregiver",
        current_user_id=current_user.id,
    )
    caregiver_id = str(caregiver["id"])

    existing = (
        supabase.table("caregiver_relationships")
        .select("*")
        .eq("patient_id", current_user.id)
        .eq("caregiver_id", caregiver_id)
        .limit(1)
        .execute()
    ).data or []

    now_iso = utc_now_iso()
    if existing:
        updated = (
            supabase.table("caregiver_relationships")
            .update({
                "permission_status": "approved",
                "relationship": payload.relationship.strip(),
                "consent_granted_at": now_iso,
            })
            .eq("id", existing[0]["id"])
            .eq("patient_id", current_user.id)
            .execute()
        )
        return RelationshipActionResponse(
            message="Caregiver consent approved.",
            relationship=updated.data[0],
        )

    inserted = (
        supabase.table("caregiver_relationships")
        .insert({
            "patient_id": current_user.id,
            "caregiver_id": caregiver_id,
            "relationship": payload.relationship.strip(),
            "permission_status": "approved",
            "consent_granted_at": now_iso,
        })
        .execute()
    )
    if not inserted.data:
        raise HTTPException(status_code=500, detail="Unable to grant caregiver consent.")
    return RelationshipActionResponse(
        message="Caregiver consent granted.",
        relationship=inserted.data[0],
    )


@router.patch("/caregivers/{relationship_id}", response_model=RelationshipActionResponse)
def update_caregiver_consent(
    relationship_id: str,
    payload: ConsentStatusUpdate,
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """Approve or revoke a caregiver relationship."""
    supabase = get_supabase(access_token=current_user.access_token)
    update_data: dict = {"permission_status": payload.status}
    if payload.status == "approved":
        update_data["consent_granted_at"] = utc_now_iso()

    updated = (
        supabase.table("caregiver_relationships")
        .update(update_data)
        .eq("id", relationship_id)
        .eq("patient_id", current_user.id)
        .execute()
    )
    if not updated.data:
        raise HTTPException(status_code=404, detail="Caregiver relationship not found")
    return RelationshipActionResponse(
        message=f"Caregiver access {payload.status}.",
        relationship=updated.data[0],
    )


# ---------------------------------------------------------------------------
# Doctor Access Consent Management (Patient approves/revokes doctors)
# ---------------------------------------------------------------------------


@router.get("/doctors", status_code=status.HTTP_200_OK)
def list_my_doctors(
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """List doctor-patient relationships (pending, approved, revoked) for the patient."""
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table("doctor_patient_relationships")
        .select("*")
        .eq("patient_id", current_user.id)
        .order("created_at", desc=True)
        .execute()
    )
    return {"relationships": res.data or []}


@router.post("/doctors/consent", response_model=RelationshipActionResponse, status_code=status.HTTP_201_CREATED)
def grant_doctor_consent(
    payload: DoctorConsentCreate,
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """Grant doctor access by doctor email (creates or approves relationship)."""
    supabase = get_supabase(access_token=current_user.access_token)
    doctor = lookup_account_by_email(
        supabase=supabase,
        email=str(payload.doctor_email),
        expected_role="doctor",
        current_user_id=current_user.id,
    )
    doctor_id = str(doctor["id"])

    existing = (
        supabase.table("doctor_patient_relationships")
        .select("*")
        .eq("patient_id", current_user.id)
        .eq("doctor_id", doctor_id)
        .limit(1)
        .execute()
    ).data or []

    now_iso = utc_now_iso()
    if existing:
        updated = (
            supabase.table("doctor_patient_relationships")
            .update({
                "access_status": "approved",
                "consent_granted_at": now_iso,
            })
            .eq("id", existing[0]["id"])
            .eq("patient_id", current_user.id)
            .execute()
        )
        return RelationshipActionResponse(
            message="Doctor access approved.",
            relationship=updated.data[0],
        )

    inserted = (
        supabase.table("doctor_patient_relationships")
        .insert({
            "patient_id": current_user.id,
            "doctor_id": doctor_id,
            "access_status": "approved",
            "consent_granted_at": now_iso,
        })
        .execute()
    )
    if not inserted.data:
        raise HTTPException(status_code=500, detail="Unable to grant doctor access.")
    return RelationshipActionResponse(
        message="Doctor access granted.",
        relationship=inserted.data[0],
    )


@router.patch("/doctors/{relationship_id}", response_model=RelationshipActionResponse)
def update_doctor_consent(
    relationship_id: str,
    payload: ConsentStatusUpdate,
    current_user: AuthenticatedUser = Depends(require_roles("patient")),
):
    """Approve or revoke a doctor-patient relationship."""
    supabase = get_supabase(access_token=current_user.access_token)
    update_data: dict = {"access_status": payload.status}
    if payload.status == "approved":
        update_data["consent_granted_at"] = utc_now_iso()

    updated = (
        supabase.table("doctor_patient_relationships")
        .update(update_data)
        .eq("id", relationship_id)
        .eq("patient_id", current_user.id)
        .execute()
    )
    if not updated.data:
        raise HTTPException(status_code=404, detail="Doctor relationship not found")
    return RelationshipActionResponse(
        message=f"Doctor access {payload.status}.",
        relationship=updated.data[0],
    )
