"""Web Push (VAPID) delivery service using pywebpush."""

from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import VAPID_CLAIMS_SUB, VAPID_PRIVATE_KEY, VAPID_PUBLIC_KEY

logger = logging.getLogger(__name__)


def is_vapid_configured() -> bool:
    return bool(VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY)


def send_web_push(
    subscription: dict[str, Any],
    payload: dict[str, Any],
) -> tuple[bool, int | None]:
    """
    Send a single Web Push notification.
    Returns (success, http_status_code_on_error).
    """
    if not is_vapid_configured():
        return False, None

    try:
        from pywebpush import WebPushException, webpush
    except ImportError:
        logger.warning("pywebpush is not installed")
        return False, None

    subscription_info = {
        "endpoint": subscription["endpoint"],
        "keys": {
            "p256dh": subscription["p256dh"],
            "auth": subscription["auth"],
        },
    }
    try:
        webpush(
            subscription_info=subscription_info,
            data=json.dumps(payload),
            vapid_private_key=VAPID_PRIVATE_KEY,
            vapid_claims={"sub": VAPID_CLAIMS_SUB},
        )
        return True, 201
    except WebPushException as exc:
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        logger.warning("WebPush delivery failed (status=%s)", status_code)
        return False, status_code
    except Exception as exc:
        logger.warning("WebPush unexpected error (%s)", type(exc).__name__)
        return False, None


def deliver_push_to_user(
    supabase: Any,
    user_id: str,
    title: str,
    body: str,
    url: str = "/patient/reminders",
    notification_type: str = "medicine_reminder",
) -> tuple[int, int]:
    """
    Deliver a Web Push message to all active browser subscriptions of a user.
    Automatically deactivates expired/gone (404/410) subscriptions.
    """
    if not is_vapid_configured():
        return 0, 0

    subs = (
        supabase.table("push_subscriptions")
        .select("*")
        .eq("user_id", user_id)
        .eq("is_active", True)
        .execute()
    ).data or []

    if not subs:
        return 0, 0

    payload = {
        "title": title,
        "body": body,
        "url": url,
        "type": notification_type,
    }

    sent = 0
    failed = 0
    for sub in subs:
        ok, status_code = send_web_push(sub, payload)
        if ok:
            sent += 1
        else:
            failed += 1
            if status_code in (404, 410):
                try:
                    supabase.table("push_subscriptions").update({"is_active": False}).eq("id", sub["id"]).execute()
                except Exception:
                    pass
    return sent, failed
