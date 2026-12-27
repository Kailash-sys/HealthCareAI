from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CaregiverConsentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    caregiver_email: EmailStr
    relationship: str = Field(default="Family", min_length=1, max_length=80)


class DoctorConsentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    doctor_email: EmailStr


class ConsentStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["approved", "revoked"]


class CaregiverAccessRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patient_email: EmailStr
    relationship: str = Field(default="Family", min_length=1, max_length=80)


class DoctorAccessRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patient_email: EmailStr


class EmergencyContactCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contact_name: str = Field(..., min_length=1, max_length=120)
    phone: str = Field(..., min_length=7, max_length=20)
    relationship: str = Field(default="Family", min_length=1, max_length=80)


class EmergencyContactRecord(BaseModel):
    id: str
    patient_id: str
    contact_name: str
    phone: str
    relationship: str
    created_at: str | None = None


class RelationshipListResponse(BaseModel):
    relationships: list[dict[str, Any]] = Field(default_factory=list)


class RelationshipActionResponse(BaseModel):
    message: str
    relationship: dict[str, Any]
