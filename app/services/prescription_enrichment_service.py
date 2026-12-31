"""
Prescription Enrichment Service.

Connects Qwen2.5-VL OCR output to the Medicine Knowledge Service and Groq LLM
while keeping Section A (Doctor's Prescription Instructions) strictly separate from
Section B (Reference Medicine Information).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from app.services import medicine_dataset, medicine_sources
from app.services.groq_service import generate_medicine_explanation
from app.services.medicine_knowledge_service import (
    MedicineNotFoundError,
    MedicineSourceUnavailableError,
    get_medicine_information_async,
)

logger = logging.getLogger(__name__)


def _extract_timing_hint(instructions: str, frequency: str) -> str:
    combined = f"{frequency} {instructions}".strip()
    if not combined or combined.upper() == "UNCLEAR":
        return ""
    return instructions if instructions and instructions.upper() != "UNCLEAR" else ""


async def _enrich_single_medicine(
    item: dict[str, Any],
    client: httpx.AsyncClient,
) -> dict[str, Any]:
    med_name = str(item.get("medicine_name") or "").strip()
    dosage = str(item.get("dosage") or "").strip()
    frequency = str(item.get("frequency") or "").strip()
    duration = str(item.get("duration") or "").strip()
    instructions = str(item.get("instructions") or "").strip()
    is_unclear = bool(item.get("is_unclear", False))

    strength_tokens = medicine_dataset.extract_strength_tokens(f"{med_name} {dosage}")
    extracted_strength = ", ".join(strength_tokens) if strength_tokens else None
    extracted_form = (
        medicine_dataset.extract_dosage_form(med_name)
        or medicine_dataset.extract_dosage_form(dosage)
        or medicine_dataset.extract_dosage_form(instructions)
    )

    prescribed_section = {
        "medicine_name_as_written": med_name,
        "prescribed_strength": extracted_strength,
        "prescribed_dosage_form": extracted_form,
        "prescribed_frequency": frequency,
        "prescribed_timing": _extract_timing_hint(instructions, frequency),
        "prescribed_duration": duration,
        "instructions": instructions,
        "is_unclear": is_unclear,
    }

    base_item: dict[str, Any] = {
        "medicine_name": med_name,
        "dosage": dosage,
        "frequency": frequency,
        "duration": duration,
        "instructions": instructions,
        "is_unclear": is_unclear,
        "extracted_strength": extracted_strength,
        "extracted_dosage_form": extracted_form,
        "prescribed_instructions": prescribed_section,
        "reference_medicine_info": None,
        "strength_match": None,
        "dosage_form_match": None,
        "match_status": "unverified",
        "verification_warnings": [],
        "ai_explanation": None,
        "verification_status": "pending_verification",
        "verified_by": None,
        "verified_at": None,
        "patient_corrected": False,
        "correction_notes": None,
        "original_ocr_snapshot": {
            "medicine_name": med_name,
            "dosage": dosage,
            "frequency": frequency,
            "duration": duration,
            "instructions": instructions,
            "extracted_strength": extracted_strength,
            "extracted_dosage_form": extracted_form,
        },
    }

    # Rule: If OCR confidence is low or medicine name is unclear, do NOT guess a similar medicine
    if is_unclear and ("UNCLEAR" in med_name.upper() or len(med_name) < 2):
        base_item["verification_warnings"].append(
            "Medicine name is unclear in OCR output; skipped automatic lookup to avoid wrong medicine match. "
            "Confirm manually with your doctor or pharmacist."
        )
        return base_item

    if is_unclear:
        base_item["verification_warnings"].append(
            "One or more prescription fields were marked UNCLEAR by OCR. Manual verification is required."
        )

    try:
        knowledge = await get_medicine_information_async(
            medicine_name=med_name,
            expected_strength=extracted_strength,
            expected_dosage_form=extracted_form,
            include_explanation=False,
            client=client,
        )
    except MedicineNotFoundError:
        base_item["verification_warnings"].append(
            f"Medicine not available in local database ('{med_name}'). Confirm details with a pharmacist."
        )
        return base_item
    except MedicineSourceUnavailableError as exc:
        base_item["verification_warnings"].append(
            f"Reference medicine sources were unavailable ({exc}). Returning OCR data only."
        )
        return base_item
    except Exception as exc:
        logger.warning("Unexpected error enriching medicine '%s': %s", med_name, type(exc).__name__)
        base_item["verification_warnings"].append(
            "Unable to retrieve reference medicine details at this time. Returning OCR data only."
        )
        return base_item

    ref_dict = knowledge.model_dump(exclude={"ai_explanation"})
    base_item["reference_medicine_info"] = ref_dict
    base_item["match_status"] = knowledge.match_status
    base_item["verification_warnings"].extend(knowledge.warnings)

    # Check strength & dosage form alignment
    if extracted_strength:
        has_strength_conflict = any(c.field == "strength" for c in knowledge.source_conflicts)
        base_item["strength_match"] = not has_strength_conflict and bool(knowledge.strength)
    if extracted_form:
        has_form_conflict = any(c.field == "dosage_form" for c in knowledge.source_conflicts)
        base_item["dosage_form_match"] = not has_form_conflict and bool(knowledge.dosage_form)

    # Generate Groq simple explanation only for external non-CSV sources
    # (CSV records must never be replaced or supplemented with Groq-generated text).
    is_fixed_csv = knowledge.field_provenance.get("source_type") == "fixed_csv"
    if not is_fixed_csv and (knowledge.matched_product or knowledge.active_ingredients):
        explanation, exp_warn = await generate_medicine_explanation(
            medicine_info=ref_dict,
            prescribed_context=prescribed_section,
        )
        if explanation is not None:
            base_item["ai_explanation"] = explanation.model_dump()
        if exp_warn:
            base_item["verification_warnings"].append(exp_warn)

    base_item["verification_warnings"] = list(dict.fromkeys(base_item["verification_warnings"]))
    return base_item


async def enrich_prescription_medicines(
    medicines: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Independently enrich each extracted prescription medicine with Medicine Knowledge
    and Groq simple explanations. Individual failures never fail the entire prescription.
    """
    if not medicines:
        return []

    async with medicine_sources.create_async_client() as client:
        tasks = [_enrich_single_medicine(item, client) for item in medicines]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    enriched: list[dict[str, Any]] = []
    for orig, res in zip(medicines, results):
        if isinstance(res, Exception):
            logger.warning("Prescription enrichment task failed: %s", type(res).__name__)
            fallback = dict(orig)
            fallback["match_status"] = "unverified"
            fallback["verification_status"] = "pending_verification"
            fallback["patient_corrected"] = False
            fallback["verification_warnings"] = [
                "Reference lookup failed for this item; returning OCR data only."
            ]
            enriched.append(fallback)
        else:
            enriched.append(res)
    return enriched
