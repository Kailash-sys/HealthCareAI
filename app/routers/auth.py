import logging
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import AuthenticatedUser, get_current_user, resolve_user_role
from app.database.connection import get_supabase
from app.schemas.auth import (
    AccountProfile,
    AccountProfileResponse,
    AccountProfileUpdate,
    AuthResponse,
    LoginRequest,
    RegisterRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

PROFILES_TABLE = "profiles"


def _ensure_profile_row(
    user_id: str,
    email: str,
    role: str,
    access_token: str,
    full_name: str = "",
    phone: str = "",
) -> dict | None:
    """Create or fetch the user's profile row in public.profiles without changing existing roles."""
    try:
        supabase = get_supabase(access_token=access_token)
        existing = (
            supabase.table(PROFILES_TABLE)
            .select("*")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
        if existing.data:
            return existing.data[0]

        payload = {
            "id": user_id,
            "email": email,
            "full_name": full_name.strip(),
            "phone": phone.strip(),
            "role": role,
        }
        inserted = supabase.table(PROFILES_TABLE).insert(payload).execute()
        return inserted.data[0] if inserted.data else payload
    except Exception as exc:
        logger.warning("Could not ensure profile row for user %s (%s)", user_id, type(exc).__name__)
        return None


@router.post("/register", response_model=AuthResponse)
def register(data: RegisterRequest):
    """Register a new Patient, Caregiver, or Doctor account via Supabase Auth."""
    try:
        supabase = get_supabase()
        response = supabase.auth.sign_up({
            "email": data.email,
            "password": data.password,
            "options": {
                "data": {
                    "role": data.role,
                    "full_name": data.full_name.strip(),
                    "phone": data.phone.strip(),
                }
            },
        })

        user = response.user
        session = response.session

        if not user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Registration failed",
            )

        access_token = session.access_token if session else None
        if access_token:
            _ensure_profile_row(
                user_id=str(user.id),
                email=str(data.email),
                role=data.role,
                access_token=access_token,
                full_name=data.full_name,
                phone=data.phone,
            )

        return AuthResponse(
            message="Registration successful. Please verify your email if required.",
            user_id=str(user.id),
            email=str(data.email),
            role=data.role,
            access_token=access_token,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Registration failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to register. Check your details.",
        )


@router.post("/login", response_model=AuthResponse)
def login(data: LoginRequest):
    """Authenticate user via Supabase Auth and return server-validated role."""
    try:
        supabase = get_supabase()
        response = supabase.auth.sign_in_with_password({
            "email": data.email,
            "password": data.password,
        })

        user = response.user
        session = response.session
        if not user or not session:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

        user_id = str(user.id)
        token = session.access_token
        metadata = getattr(user, "user_metadata", None) or {}
        role = resolve_user_role(user_id=user_id, access_token=token, user_metadata=metadata)

        # Ensure a profile row exists on first login (e.g. after email verification)
        _ensure_profile_row(
            user_id=user_id,
            email=str(getattr(user, "email", "") or data.email),
            role=role,
            access_token=token,
            full_name=str(metadata.get("full_name") or ""),
            phone=str(metadata.get("phone") or ""),
        )

        return AuthResponse(
            message="Login successful",
            user_id=user_id,
            email=str(getattr(user, "email", "") or data.email),
            role=role,
            access_token=token,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Login failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )


@router.get("/me", response_model=AccountProfileResponse)
def get_my_account_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Return the authenticated user's profile and server-validated role."""
    supabase = get_supabase(access_token=current_user.access_token)
    try:
        res = (
            supabase.table(PROFILES_TABLE)
            .select("*")
            .eq("id", current_user.id)
            .limit(1)
            .execute()
        )
        if res.data:
            row = res.data[0]
            return AccountProfileResponse(
                message="Account profile retrieved successfully",
                profile=AccountProfile(
                    id=str(row.get("id", current_user.id)),
                    email=str(row.get("email") or current_user.email),
                    full_name=str(row.get("full_name") or ""),
                    phone=str(row.get("phone") or ""),
                    role=current_user.role,
                    age=row.get("age"),
                    gender=str(row.get("gender") or ""),
                    address=str(row.get("address") or ""),
                    created_at=row.get("created_at"),
                    updated_at=row.get("updated_at"),
                ),
            )
    except Exception as exc:
        logger.warning("Error fetching /auth/me for user %s (%s)", current_user.id, type(exc).__name__)

    return AccountProfileResponse(
        message="Account profile retrieved successfully",
        profile=AccountProfile(
            id=current_user.id,
            email=current_user.email,
            role=current_user.role,
        ),
    )


@router.put("/me", response_model=AccountProfileResponse)
def update_my_account_profile(
    payload: AccountProfileUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """
    Update current user's profile fields (full_name, phone, optional patient fields).
    Role cannot be modified via this endpoint.
    """
    update_fields = payload.model_dump(exclude_none=True)
    if not update_fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one field must be provided for update",
        )

    supabase = get_supabase(access_token=current_user.access_token)
    try:
        existing = (
            supabase.table(PROFILES_TABLE)
            .select("id")
            .eq("id", current_user.id)
            .limit(1)
            .execute()
        )
        if not existing.data:
            insert_data = {
                "id": current_user.id,
                "email": current_user.email,
                "role": current_user.role,
                **update_fields,
            }
            res = supabase.table(PROFILES_TABLE).insert(insert_data).execute()
        else:
            res = (
                supabase.table(PROFILES_TABLE)
                .update(update_fields)
                .eq("id", current_user.id)
                .execute()
            )

        if not res.data:
            raise HTTPException(status_code=500, detail="Unable to update account profile")
        row = res.data[0]
        return AccountProfileResponse(
            message="Account profile updated successfully",
            profile=AccountProfile(
                id=str(row.get("id", current_user.id)),
                email=str(row.get("email") or current_user.email),
                full_name=str(row.get("full_name") or ""),
                phone=str(row.get("phone") or ""),
                role=current_user.role,
                age=row.get("age"),
                gender=str(row.get("gender") or ""),
                address=str(row.get("address") or ""),
                created_at=row.get("created_at"),
                updated_at=row.get("updated_at"),
            ),
        )
    except HTTPException:
        raise
    except Exception:
        logger.exception("Error updating account profile for user %s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update account profile",
        )
