from fastapi import APIRouter, Depends, Query, status

from app.core.config import VAPID_PUBLIC_KEY
from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.notifications import (
    NotificationListResponse,
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
    PushSubscriptionCreate,
    PushUnsubscribeRequest,
    TestPushResponse,
    VapidPublicKeyResponse,
)
from app.services import notification_service
from app.services.push_service import is_vapid_configured

router = APIRouter(
    prefix="/notifications",
    tags=["Notifications & Web Push"],
)


@router.get("/vapid-public-key", response_model=VapidPublicKeyResponse)
def get_vapid_public_key(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Return the public VAPID key needed by the browser PushManager."""
    return VapidPublicKeyResponse(
        configured=is_vapid_configured(),
        public_key=VAPID_PUBLIC_KEY or "",
    )


@router.post("/subscribe", status_code=status.HTTP_201_CREATED)
def subscribe_to_push(
    payload: PushSubscriptionCreate,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Register or refresh a browser Web Push subscription for the authenticated user."""
    sub = notification_service.register_push_subscription(current_user=current_user, payload=payload)
    return {"message": "Push subscription saved", "subscription": sub}


@router.post("/unsubscribe", status_code=status.HTTP_200_OK)
def unsubscribe_from_push(
    payload: PushUnsubscribeRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Remove a browser Web Push subscription belonging to the authenticated user."""
    notification_service.unregister_push_subscription(current_user=current_user, endpoint=payload.endpoint)
    return {"message": "Push subscription removed"}


@router.get("/preferences", response_model=NotificationPreferencesResponse)
def get_notification_preferences(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Get notification preferences for the authenticated user."""
    return notification_service.get_preferences(current_user=current_user)


@router.put("/preferences", response_model=NotificationPreferencesResponse)
def update_notification_preferences(
    payload: NotificationPreferencesUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Update notification preferences for the authenticated user."""
    return notification_service.update_preferences(current_user=current_user, payload=payload)


@router.post("/test-push", response_model=TestPushResponse)
def trigger_test_push(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Send a test Web Push notification to the authenticated user's active devices."""
    return notification_service.send_test_push_notification(current_user=current_user)


@router.get("", response_model=NotificationListResponse)
def list_my_notifications(
    limit: int = Query(default=50, ge=1, le=200),
    unread_only: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """List in-app and push notifications for the authenticated user."""
    rows, unread = notification_service.list_notifications(
        current_user=current_user,
        limit=limit,
        unread_only=unread_only,
    )
    return {"notifications": rows, "unread_count": unread}


@router.patch("/read-all", status_code=status.HTTP_200_OK)
def mark_all_read(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Mark all notifications as read for the authenticated user."""
    count = notification_service.mark_all_notifications_read(current_user=current_user)
    return {"message": "All notifications marked as read", "updated_count": count}


@router.patch("/{notification_id}/read", status_code=status.HTTP_200_OK)
def mark_one_read(
    notification_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Mark a single notification as read."""
    notif = notification_service.mark_notification_read(
        current_user=current_user,
        notification_id=notification_id,
    )
    return {"message": "Notification marked as read", "notification": notif}


@router.delete("/{notification_id}", status_code=status.HTTP_200_OK)
def dismiss_notification(
    notification_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Delete or dismiss a notification belonging to the authenticated user."""
    notification_service.delete_notification(
        current_user=current_user,
        notification_id=notification_id,
    )
    return {"message": "Notification dismissed"}
