"""Notification management, preferences, push subscription CRUD, and idempotent delivery."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException, status

from app.core.security import AuthenticatedUser
from app.database.connection import get_supabase
from app.schemas.notifications import (
    NotificationPreferencesUpdate,
    PushSubscriptionCreate,
)
from app.services.push_service import deliver_push_to_user, is_vapid_configured
from app.services.relationship_service import utc_now_iso

logger = logging.getLogger(__name__)

SUBS_TABLE = "push_subscriptions"
PREFS_TABLE = "notification_preferences"
NOTIFS_TABLE = "notifications"


def register_push_subscription(
    current_user: AuthenticatedUser,
    payload: PushSubscriptionCreate,
) -> dict[str, Any]:
    supabase = get_supabase(access_token=current_user.access_token)
    existing = (
        supabase.table(SUBS_TABLE)
        .select("*")
        .eq("endpoint", payload.endpoint)
        .limit(1)
        .execute()
    ).data or []

    row_data = {
        "user_id": current_user.id,
        "endpoint": payload.endpoint,
        "p256dh": payload.keys.p256dh,
        "auth": payload.keys.auth,
        "user_agent": payload.user_agent,
        "is_active": True,
    }

    if existing:
        res = (
            supabase.table(SUBS_TABLE)
            .update(row_data)
            .eq("id", existing[0]["id"])
            .eq("user_id", current_user.id)
            .execute()
        )
    else:
        res = supabase.table(SUBS_TABLE).insert(row_data).execute()

    if not res.data:
        raise HTTPException(status_code=500, detail="Unable to save push subscription.")
    return res.data[0]


def unregister_push_subscription(
    current_user: AuthenticatedUser,
    endpoint: str,
) -> None:
    supabase = get_supabase(access_token=current_user.access_token)
    supabase.table(SUBS_TABLE).delete().eq("endpoint", endpoint).eq("user_id", current_user.id).execute()


def get_preferences(current_user: AuthenticatedUser) -> dict[str, Any]:
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table(PREFS_TABLE)
        .select("*")
        .eq("user_id", current_user.id)
        .limit(1)
        .execute()
    ).data or []
    if res:
        return res[0]
    return {
        "user_id": current_user.id,
        "push_enabled": True,
        "reminder_notifications_enabled": True,
        "missed_dose_alerts_enabled": True,
        "caregiver_alerts_enabled": True,
        "updated_at": None,
    }


def update_preferences(
    current_user: AuthenticatedUser,
    payload: NotificationPreferencesUpdate,
) -> dict[str, Any]:
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one preference field must be provided.",
        )

    supabase = get_supabase(access_token=current_user.access_token)
    existing = (
        supabase.table(PREFS_TABLE)
        .select("user_id")
        .eq("user_id", current_user.id)
        .limit(1)
        .execute()
    ).data or []

    if existing:
        res = supabase.table(PREFS_TABLE).update(updates).eq("user_id", current_user.id).execute()
    else:
        res = supabase.table(PREFS_TABLE).insert({"user_id": current_user.id, **updates}).execute()

    if not res.data:
        raise HTTPException(status_code=500, detail="Unable to update notification preferences.")
    return res.data[0]


def list_notifications(
    current_user: AuthenticatedUser,
    limit: int = 50,
    unread_only: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    supabase = get_supabase(access_token=current_user.access_token)
    query = (
        supabase.table(NOTIFS_TABLE)
        .select("*")
        .eq("user_id", current_user.id)
        .order("created_at", desc=True)
        .limit(limit)
    )
    if unread_only:
        query = query.neq("status", "read")
    rows = query.execute().data or []

    unread_res = (
        supabase.table(NOTIFS_TABLE)
        .select("id")
        .eq("user_id", current_user.id)
        .neq("status", "read")
        .execute()
    ).data or []
    return rows, len(unread_res)


def mark_notification_read(current_user: AuthenticatedUser, notification_id: str) -> dict[str, Any]:
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table(NOTIFS_TABLE)
        .update({"status": "read", "read_at": utc_now_iso()})
        .eq("id", notification_id)
        .eq("user_id", current_user.id)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=404, detail="Notification not found.")
    return res.data[0]


def mark_all_notifications_read(current_user: AuthenticatedUser) -> int:
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table(NOTIFS_TABLE)
        .update({"status": "read", "read_at": utc_now_iso()})
        .eq("user_id", current_user.id)
        .neq("status", "read")
        .execute()
    )
    return len(res.data or [])


def delete_notification(current_user: AuthenticatedUser, notification_id: str) -> None:
    supabase = get_supabase(access_token=current_user.access_token)
    res = (
        supabase.table(NOTIFS_TABLE)
        .delete()
        .eq("id", notification_id)
        .eq("user_id", current_user.id)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=404, detail="Notification not found.")


def send_test_push_notification(current_user: AuthenticatedUser) -> dict[str, Any]:
    """Create a test notification and deliver a Web Push to the user's active devices."""
    supabase = get_supabase(access_token=current_user.access_token)
    title = "ArogyaSetu AI — Test Reminder"
    body = "Push notifications are active on this device."
    action_url = "/caregiver" if current_user.role == "caregiver" else "/patient/reminders"

    sent, failed = deliver_push_to_user(
        supabase=supabase,
        user_id=current_user.id,
        title=title,
        body=body,
        url=action_url,
        notification_type="test_push",
    )

    msg = (
        f"Test push delivered to {sent} device(s)."
        if sent > 0
        else (
            "VAPID keys are not configured on the backend; in-app test notification skipped."
            if not is_vapid_configured()
            else "No active browser push subscriptions found for your account."
        )
    )
    return {
        "success": sent > 0,
        "message": msg,
        "sent_count": sent,
        "failed_count": failed,
        "notification": None,
    }


def create_and_deliver_notification(
    supabase_admin: Any,
    *,
    user_id: str,
    patient_id: str | None,
    reminder_id: str | None,
    dose_log_id: str | None,
    notification_type: str,
    title: str,
    message: str,
    action_url: str,
    dedupe_key: str,
    allow_push: bool = True,
) -> dict[str, Any] | None:
    """
    Idempotently create an in-app notification using `dedupe_key` and optionally send Web Push.
    Returns the created notification row, or None if already created.
    """
    existing = (
        supabase_admin.table(NOTIFS_TABLE)
        .select("id")
        .eq("dedupe_key", dedupe_key)
        .limit(1)
        .execute()
    ).data or []
    if existing:
        return None

    sent_count = 0
    if allow_push:
        sent_count, _ = deliver_push_to_user(
            supabase=supabase_admin,
            user_id=user_id,
            title=title,
            body=message,
            url=action_url,
            notification_type=notification_type,
        )

    now_iso = utc_now_iso()
    insert_payload = {
        "user_id": user_id,
        "patient_id": patient_id,
        "reminder_id": reminder_id,
        "dose_log_id": dose_log_id,
        "notification_type": notification_type,
        "title": title,
        "message": message,
        "action_url": action_url,
        "dedupe_key": dedupe_key,
        "status": "sent" if sent_count > 0 else "pending",
        "sent_at": now_iso if sent_count > 0 else None,
    }
    res = supabase_admin.table(NOTIFS_TABLE).insert(insert_payload).execute()
    return res.data[0] if res.data else None
