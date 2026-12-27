import logging
from dataclasses import dataclass
from typing import Literal
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database.connection import get_supabase

logger = logging.getLogger(__name__)

VALID_ROLES = ("patient", "caregiver", "doctor")
RoleType = Literal["patient", "caregiver", "doctor"]

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Represents a verified Supabase user and their server-validated role."""
    id: str
    access_token: str
    email: str = ""
    role: RoleType = "patient"


def _normalize_role(raw_role: object) -> RoleType:
    candidate = str(raw_role or "").strip().lower()
    if candidate in VALID_ROLES:
        return candidate  # type: ignore[return-value]
    return "patient"


def resolve_user_role(user_id: str, access_token: str, user_metadata: dict | None = None) -> RoleType:
    """
    Resolve the user's authoritative role from public.profiles in Supabase.
    Falls back to Supabase Auth user_metadata only if no profile row exists yet.
    """
    try:
        supabase = get_supabase(access_token=access_token)
        res = (
            supabase.table("profiles")
            .select("role")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
        if res.data and res.data[0].get("role"):
            return _normalize_role(res.data[0]["role"])
    except Exception as exc:
        logger.debug("Profile role lookup fallback for user %s (%s)", user_id, type(exc).__name__)

    if isinstance(user_metadata, dict) and user_metadata.get("role"):
        return _normalize_role(user_metadata.get("role"))
    return "patient"


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """
    Verify the Bearer access token with Supabase Auth server-side
    and return the authenticated user's UUID, email, token, and DB-validated role.
    """
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials.strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        supabase = get_supabase()
        user_response = supabase.auth.get_user(token)
    except Exception as exc:
        logger.warning("Supabase token verification failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_obj = getattr(user_response, "user", None) if user_response else None
    if not user_obj or not getattr(user_obj, "id", None):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = str(user_obj.id)
    email = str(getattr(user_obj, "email", "") or "")
    metadata = getattr(user_obj, "user_metadata", None) or {}
    role = resolve_user_role(user_id=user_id, access_token=token, user_metadata=metadata)

    return AuthenticatedUser(
        id=user_id,
        access_token=token,
        email=email,
        role=role,
    )


def require_roles(*allowed_roles: RoleType):
    """FastAPI dependency enforcing server-validated role membership."""
    def _role_guard(current_user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access restricted to {', '.join(allowed_roles)} accounts.",
            )
        return current_user

    return _role_guard
