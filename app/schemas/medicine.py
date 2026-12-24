from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ExtractedMedicineItem(BaseModel):
    raw_name: str
    normalized_name: str
    strength: str | None = None
    ocr_confidence: float | None = None
    needs_confirmation: bool = True


class MedicineExtractResponse(BaseModel):
    raw_ocr_lines: list[str]
    extracted_medicines: list[ExtractedMedicineItem]
    requires_confirmation: bool = True
    message: str


class MedicineInputItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=150, examples=["Paracetamol"])
    strength: str | None = Field(default=None, max_length=50, examples=["500mg"])

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Medicine name must be at least 2 characters")
        return cleaned

    @field_validator("strength")
    @classmethod
    def validate_strength(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class SafetyCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_mode: Literal["image_confirmed", "manual"] = "manual"
    medicines: list[MedicineInputItem] = Field(..., min_length=1, max_length=20)


class NormalizedMedicineRecord(BaseModel):
    name: str
    us_generic_name: str
    strength: str | None = None


class FDAMedicineSummary(BaseModel):
    query_name: str
    normalized_us_name: str
    found: bool
    generic_names: list[str] = []
    brand_names: list[str] = []
    indications: str | None = None
    warnings: str | None = None


class DrugInteractionResult(BaseModel):
    drug_a: str
    drug_b: str
    interaction_found: bool
    severity: str
    description: str
    evidence: list[str] = []
    source: str = "OpenFDA Drug Label"


class MedicineSafetyReport(BaseModel):
    id: str
    user_id: str
    input_mode: str
    medicines: list[NormalizedMedicineRecord]
    fda_details: list[FDAMedicineSummary]
    interactions: list[DrugInteractionResult]
    disclaimer: str
    created_at: str | None = None


class SafetyCheckResponse(BaseModel):
    message: str
    report: MedicineSafetyReport


class SafetyReportListResponse(BaseModel):
    reports: list[MedicineSafetyReport]
