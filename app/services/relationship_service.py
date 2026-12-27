"""Shared relationship, consent verification, and emergency contact helpers."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status

logger = logging.getLogger(__name__)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def lookup_account_by_email(
    supabase: Any,
    email: str,
    expected_role: str,
    current_user_id: str,
) -> dict[str, Any]:
    """
    Resolve an exact email to a Supabase profile using the SECURITY DEFINER RPC
    and validate that it matches the expected role and is not the caller itself.
    """
    try:
        res = supabase.rpc("lookup_account_by_email", {"target_email": email.strip()}).execute()
    except Exception as exc:
        logger.warning("Account lookup RPC failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to look up account by email.",
        )

    rows = res.data or []
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No {expected_role} account found for email '{email}'.",
        )

    account = rows[0]
    if str(account.get("id")) == current_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot create a relationship with your own account.",
        )

    actual_role = str(account.get("role") or "").lower()
    if actual_role != expected_role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Account '{email}' is registered as '{actual_role}', not '{expected_role}'.",
        )
    return account


def verify_caregiver_consent(supabase: Any, caregiver_id: str, patient_id: str) -> dict[str, Any]:
    """Ensure an active 'approved' caregiver relationship exists; otherwise raise 403."""
    res = (
        supabase.table("caregiver_relationships")
        .select("*")
        .eq("caregiver_id", caregiver_id)
        .eq("patient_id", patient_id)
        .eq("permission_status", "approved")
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: patient has not granted or has revoked caregiver consent.",
        )
    return res.data[0]


def verify_doctor_consent(supabase: Any, doctor_id: str, patient_id: str) -> dict[str, Any]:
    """Ensure an active 'approved' doctor-patient relationship exists; otherwise raise 403."""
    res = (
        supabase.table("doctor_patient_relationships")
        .select("*")
        .eq("doctor_id", doctor_id)
        .eq("patient_id", patient_id)
        .eq("access_status", "approved")
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: patient has not granted or has revoked doctor access.",
        )
    return res.data[0]
