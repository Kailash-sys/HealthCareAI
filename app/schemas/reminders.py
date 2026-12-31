from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

FrequencyLiteral = Literal["once_daily", "twice_daily", "three_times_daily", "custom"]
ReminderStatusLiteral = Literal["active", "paused", "completed", "deleted"]
DoseActionLiteral = Literal["taken", "skipped"]

TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def _validate_times_list(times: list[str]) -> list[str]:
    if not times:
        raise ValueError("At least one scheduled daily time (HH:MM) is required.")
    cleaned: list[str] = []
    for raw in times:
        t = str(raw).strip()
        if not TIME_PATTERN.match(t):
            raise ValueError(f"Invalid time '{t}'. Expected 24-hour HH:MM format (e.g., '08:00', '20:30').")
        if t not in cleaned:
            cleaned.append(t)
    cleaned.sort()
    return cleaned


def _validate_timezone(tz: str) -> str:
    cleaned = (tz or "").strip()
    if not cleaned:
        raise ValueError("Timezone must not be empty.")
    try:
        ZoneInfo(cleaned)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValueError(f"Invalid IANA timezone '{cleaned}' (e.g., 'Asia/Kolkata', 'UTC').") from exc
    return cleaned


class ReminderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: str | None = None
    prescription_id: str | None = None
    medicine_name: str = Field(..., min_length=1, max_length=200)
    active_ingredient: str | None = Field(default=None, max_length=300)
    strength: str | None = Field(default=None, max_length=100)
    dosage_form: str | None = Field(default=None, max_length=100)
    prescribed_dose: str | None = Field(default=None, max_length=200)
    instructions: str | None = Field(default=None, max_length=500)
    frequency: FrequencyLiteral = "once_daily"
    scheduled_times: list[str] = Field(..., min_length=1, max_length=12)
    start_date: date
    end_date: date | None = None
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=80)

    @field_validator("medicine_name")
    @classmethod
    def check_medicine_name(cls, v: str) -> str:
        cleaned = " ".join(v.strip().split())
        if not cleaned:
            raise ValueError("Medicine name must not be blank.")
        return cleaned

    @field_validator("scheduled_times")
    @classmethod
    def check_times(cls, v: list[str]) -> list[str]:
        return _validate_times_list(v)

    @field_validator("timezone")
    @classmethod
    def check_tz(cls, v: str) -> str:
        return _validate_timezone(v)

    @model_validator(mode="after")
    def check_date_range(self) -> "ReminderCreateRequest":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date.")
        return self


class ReminderUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medicine_name: str | None = Field(default=None, min_length=1, max_length=200)
    active_ingredient: str | None = Field(default=None, max_length=300)
    strength: str | None = Field(default=None, max_length=100)
    dosage_form: str | None = Field(default=None, max_length=100)
    prescribed_dose: str | None = Field(default=None, max_length=200)
    instructions: str | None = Field(default=None, max_length=500)
    frequency: FrequencyLiteral | None = None
    scheduled_times: list[str] | None = Field(default=None, min_length=1, max_length=12)
    start_date: date | None = None
    end_date: date | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=80)

    @field_validator("medicine_name")
    @classmethod
    def check_medicine_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = " ".join(v.strip().split())
        if not cleaned:
            raise ValueError("Medicine name must not be blank.")
        return cleaned

    @field_validator("scheduled_times")
    @classmethod
    def check_times(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return _validate_times_list(v)

    @field_validator("timezone")
    @classmethod
    def check_tz(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return _validate_timezone(v)

    @model_validator(mode="after")
    def check_date_range(self) -> "ReminderUpdateRequest":
        if self.start_date is not None and self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date.")
        return self


class DoseRecordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheduled_at: datetime
    status: DoseActionLiteral
    notes: str | None = Field(default=None, max_length=500)


class ReminderRecord(BaseModel):
    id: str
    patient_id: str
    prescription_id: str | None = None
    medicine_name: str
    active_ingredient: str | None = None
    strength: str | None = None
    dosage_form: str | None = None
    prescribed_dose: str | None = None
    instructions: str | None = None
    frequency: str
    scheduled_times: list[str] = Field(default_factory=list)
    start_date: str
    end_date: str | None = None
    timezone: str
    status: str
    created_by: str
    created_at: str | None = None
    updated_at: str | None = None


class ReminderSingleResponse(BaseModel):
    message: str
    reminder: ReminderRecord


class ReminderListResponse(BaseModel):
    patient_id: str
    reminders: list[ReminderRecord] = Field(default_factory=list)


class ScheduledOccurrence(BaseModel):
    reminder_id: str
    patient_id: str
    medicine_name: str
    strength: str | None = None
    dosage_form: str | None = None
    prescribed_dose: str | None = None
    instructions: str | None = None
    scheduled_at: str
    local_time: str
    timezone: str
    status: str
    dose_log_id: str | None = None
    recorded_at: str | None = None


class ScheduleResponse(BaseModel):
    patient_id: str
    date_range: str
    occurrences: list[ScheduledOccurrence] = Field(default_factory=list)


class DoseLogRecord(BaseModel):
    id: str
    reminder_id: str | None = None
    patient_id: str
    medicine_name_snapshot: str = ""
    scheduled_at: str
    status: str
    recorded_at: str
    recorded_by: str
    notes: str | None = None
    created_at: str | None = None


class DoseRecordResponse(BaseModel):
    message: str
    dose_log: DoseLogRecord


class DoseHistoryResponse(BaseModel):
    patient_id: str
    dose_logs: list[DoseLogRecord] = Field(default_factory=list)


class PrescriptionReminderCandidate(BaseModel):
    medicine_index: int = 0
    medicine_name: str
    strength: str | None = None
    dosage_form: str | None = None
    prescribed_dose: str | None = None
    instructions: str | None = None
    is_unclear: bool = False
    verification_status: str = "pending_verification"
    can_prefill: bool = False


class PrescriptionCandidatesResponse(BaseModel):
    prescription_id: str
    patient_id: str
    doctor_name: str = ""
    candidates: list[PrescriptionReminderCandidate] = Field(default_factory=list)
    note: str = "Review and confirm details before creating a reminder."
