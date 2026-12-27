from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field

from app.schemas.medicine_knowledge import MedicineAIExplanation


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
