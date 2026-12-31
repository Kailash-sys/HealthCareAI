from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class SourceRecord(BaseModel):
    name: str
    url: str | None = None
    label_date: str | None = None
    set_id: str | None = None
    matched_via: str = ""
    fields_provided: list[str] = Field(default_factory=list)


class SourceConflict(BaseModel):
    field: str
    details: str
    values_by_source: dict[str, Any] = Field(default_factory=dict)


class ProductCandidate(BaseModel):
    product_name: str = ""
    composition: list[str] = Field(default_factory=list)
    strength: list[str] = Field(default_factory=list)
    dosage_form: str | None = None
    manufacturer: str | None = None
    country: str | None = None
    source: str = ""
    set_id: str | None = None
    discontinued: bool = False


class MedicineAIExplanation(BaseModel):
    summary: str = ""
    what_it_is_used_for: str = ""
    active_ingredients_explained: str = ""
    safety_warnings_explained: str = ""
    common_side_effects: list[str] = Field(default_factory=list)
    serious_side_effects: list[str] = Field(default_factory=list)
    contraindications_explained: str = ""
    how_typically_taken_explained: str = ""
    storage_instructions_explained: str = ""
    emergency_and_overdose_explained: str = ""
    missing_information: list[str] = Field(default_factory=list)
    verification_note: str = ""
    source_references: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "This explanation is generated from retrieved product data for informational support only "
        "and does not replace a doctor's or pharmacist's advice."
    )


class MedicineKnowledgeResponse(BaseModel):
    success: bool = True
    medicine_id: str | None = None
    query: str
    matched_product: str | None = None
    match_status: Literal["verified", "possible", "unverified"] = "unverified"
    match_confidence: Literal["high", "medium", "low"] = "low"
    verification_status: str | None = None
    active_ingredients: list[str] = Field(default_factory=list)
    strength: list[str] = Field(default_factory=list)
    dosage_form: str | None = None
    typical_dosage: str | None = None
    overdose_information: str | None = None
    manufacturer: str | None = None
    country: str | None = None
    medication_type: str | None = None
    used_for: str | None = None
    safety_and_risks: dict[str, Any] = Field(default_factory=dict)
    boxed_warnings: str | None = None
    contraindications: str | None = None
    side_effects: str | None = None
    how_typically_taken: str | None = None
    storage_and_handling: str | None = None
    emergency_info: str | None = None
    sources: list[SourceRecord] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    label_date: str | None = None
    source_conflicts: list[SourceConflict] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    candidates: list[ProductCandidate] = Field(default_factory=list)
    field_provenance: dict[str, str] = Field(default_factory=dict)
    ai_explanation: MedicineAIExplanation | None = None
    disclaimer: str = (
        "Information is based on retrieved product data and US/Indian regulatory references. "
        "Approved uses, brands, and strengths may differ by country. Confirm with a qualified doctor or pharmacist."
    )


class MedicineSearchRequest(BaseModel):
    medicine_name: str = Field(..., min_length=2, max_length=150)
    set_id: str | None = None
    include_explanation: bool = True


class MedicineExplainRequest(BaseModel):
    medicine_info: dict[str, Any]


class MedicineExplainResponse(BaseModel):
    success: bool = True
    query: str = ""
    match_status: str = "unverified"
    ai_explanation: MedicineAIExplanation | None = None
    warnings: list[str] = Field(default_factory=list)


class FixedMedicineRecord(BaseModel):
    medicine_id: str
    medicine_name: str
    manufacturer: str | None = None
    active_ingredient: str | None = None
    strength: str | None = None
    dosage_form: str | None = None
    typical_dosage: str | None = None
    how_typically_taken: str | None = None
    usage: str | None = None
    emergency_info: str | None = None
    storage_and_handling: str | None = None
    safety_warnings: str | None = None
    common_side_effects: str | None = None
    overdose_information: str | None = None
    source_name: str | None = None
    source_url: str | None = None
    verification_status: Literal["verified", "partially_verified", "needs_verification"] = "needs_verification"


class FixedMedicineListResponse(BaseModel):
    count: int
    medicines: list[FixedMedicineRecord] = Field(default_factory=list)
