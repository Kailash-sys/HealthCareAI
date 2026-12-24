import logging
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, get_current_user
from app.database.connection import get_supabase
from app.schemas.patient import (
    PatientProfileCreate,
    PatientProfileResponse,
    PatientProfileUpdate,
)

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
    current_user: AuthenticatedUser = Depends(get_current_user),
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
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Patient profile already exists",
            )

        # Always derive `id` from the verified Supabase user, never from request body
        profile_data = {
            "id": current_user.id,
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
