from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.medicine_knowledge import MedicineAIExplanation

VerificationStatusLiteral = Literal[
    "pending_verification",
    "verified",
    "correction_required",
]


class PrescribedInstructions(BaseModel):
    """Section A: Doctor's prescribed details extracted from the prescription."""
    medicine_name_as_written: str
    prescribed_strength: str | None = None
    prescribed_dosage_form: str | None = None
    prescribed_frequency: str = ""
    prescribed_timing: str = ""
    prescribed_duration: str = ""
    instructions: str = ""
    is_unclear: bool = False


class PrescriptionMedicineItem(BaseModel):
    # Backward-compatible fields consumed by existing frontend
    medicine_name: str
    dosage: str
    frequency: str
    duration: str
    instructions: str
    is_unclear: bool = False

    # Extended fields: Section A (Prescribed) & Section B (Reference Knowledge) kept strictly separate
    extracted_strength: str | None = None
    extracted_dosage_form: str | None = None
    prescribed_instructions: PrescribedInstructions | None = None
    reference_medicine_info: dict[str, Any] | None = None
    strength_match: bool | None = None
    dosage_form_match: bool | None = None
    match_status: str = "unverified"
    verification_warnings: list[str] = Field(default_factory=list)
    ai_explanation: MedicineAIExplanation | None = None

    # Phase 4: Patient medicine verification & audit fields
    verification_status: VerificationStatusLiteral = "pending_verification"
    verified_by: str | None = None
    verified_at: str | None = None
    patient_corrected: bool = False
    correction_notes: str | None = None
    original_ocr_snapshot: dict[str, Any] | None = None


class PrescriptionMedicineVerifyRequest(BaseModel):
    """Patient review, correction, and verification payload for a single extracted medicine."""
    model_config = ConfigDict(extra="forbid")

    action: Literal["verify", "request_correction"] = "verify"
    medicine_name: str | None = Field(default=None, min_length=1, max_length=200)
    dosage: str | None = Field(default=None, max_length=200)
    frequency: str | None = Field(default=None, max_length=200)
    duration: str | None = Field(default=None, max_length=200)
    instructions: str | None = Field(default=None, max_length=500)
    extracted_strength: str | None = Field(default=None, max_length=100)
    extracted_dosage_form: str | None = Field(default=None, max_length=100)
    correction_notes: str | None = Field(default=None, max_length=500)


class PrescriptionMedicineVerifyResponse(BaseModel):
    success: bool = True
    message: str
    prescription_id: str
    medicine_index: int
    medicine: PrescriptionMedicineItem


class PrescriptionUploadResponse(BaseModel):
    success: bool = True
    prescription_id: str | None = None
    filename: str
    patient_name: str = ""
    doctor_name: str = ""
    medicines: list[PrescriptionMedicineItem] = Field(default_factory=list)
    other_instructions: list[str] = Field(default_factory=list)
    extracted_text: str = ""
    requires_professional_confirmation: bool = True
    disclaimer: str
    created_at: str | None = None


class PrescriptionRecord(BaseModel):
    id: str
    user_id: str
    filename: str
    patient_name: str = ""
    doctor_name: str = ""
    medicines: list[PrescriptionMedicineItem] = Field(default_factory=list)
    other_instructions: list[str] = Field(default_factory=list)
    extracted_text: str = ""
    requires_professional_confirmation: bool = True
    disclaimer: str
    created_at: str | None = None


class PrescriptionListResponse(BaseModel):
    prescriptions: list[PrescriptionRecord]


class PrescriptionSingleResponse(BaseModel):
    success: bool = True
    prescription: PrescriptionRecord


class QwenHealthResponse(BaseModel):
    available: bool
    details: dict = {}
