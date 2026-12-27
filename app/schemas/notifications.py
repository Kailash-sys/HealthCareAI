from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class PushSubscriptionKeys(BaseModel):
    p256dh: str = Field(..., min_length=10)
    auth: str = Field(..., min_length=6)


class PushSubscriptionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: str = Field(..., min_length=10, max_length=2000)
    keys: PushSubscriptionKeys
    user_agent: str = Field(default="", max_length=500)


class PushUnsubscribeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    endpoint: str = Field(..., min_length=10, max_length=2000)


class NotificationPreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    push_enabled: bool | None = None
    reminder_notifications_enabled: bool | None = None
    missed_dose_alerts_enabled: bool | None = None
    caregiver_alerts_enabled: bool | None = None


class NotificationPreferencesResponse(BaseModel):
    user_id: str
    push_enabled: bool = True
    reminder_notifications_enabled: bool = True
    missed_dose_alerts_enabled: bool = True
    caregiver_alerts_enabled: bool = True
    updated_at: str | None = None


class NotificationRecord(BaseModel):
    id: str
    user_id: str
    patient_id: str | None = None
    reminder_id: str | None = None
    dose_log_id: str | None = None
    notification_type: Literal[
        "medicine_reminder",
        "missed_dose_patient",
        "missed_dose_caregiver",
        "test_push",
    ]
    title: str
    message: str
    action_url: str = "/patient/reminders"
    status: str
    created_at: str | None = None
    sent_at: str | None = None
    read_at: str | None = None


class NotificationListResponse(BaseModel):
    notifications: list[NotificationRecord] = Field(default_factory=list)
    unread_count: int = 0


class VapidPublicKeyResponse(BaseModel):
    configured: bool
    public_key: str = ""


class TestPushResponse(BaseModel):
    success: bool
    message: str
    sent_count: int = 0
    failed_count: int = 0
    notification: dict[str, Any] | None = None
