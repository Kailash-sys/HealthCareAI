"""
Orchestration service for the Medicine Safety Checker module.
Coordinates OCR + LLM extraction, FDA drug info lookup, deterministic interaction checking,
and Supabase persistence under the authenticated patient's RLS context.
"""

from __future__ import annotations

import logging
from typing import Any

from app.database.connection import get_supabase
from app.services.fda_service import fetch_fda_drug_info, to_us_name
from app.services.interaction_service import check_all_interactions
from app.services.medicine_extractor import extract_medicines_structured
from app.services.ocr_service import extract_text_with_confidence
from app.services.text_cleaner import clean_text

logger = logging.getLogger(__name__)

REPORTS_TABLE = "medicine_safety_reports"

SAFETY_DISCLAIMER = (
    "This tool is for informational support only and uses OpenFDA drug labels, which are not "
    "a complete drug interaction database. Always confirm medicine names, strengths, and "
    "potential interactions with a licensed doctor or pharmacist."
)


def extract_medicines_from_images(image_files: list[tuple[str, bytes]]) -> dict[str, Any]:
    """
    Step 1 (Image Flow): Run EasyOCR + text cleaning + Groq structuring.
    Returns candidate medicines for patient confirmation without running interaction checks.
    """
    all_detections: list[dict[str, Any]] = []
    raw_lines: list[str] = []

    for _filename, content in image_files:
        detections = extract_text_with_confidence(content)
        all_detections.extend(detections)
        raw_lines.extend(det["text"] for det in detections)

    if not raw_lines:
        return {
            "raw_ocr_lines": [],
            "extracted_medicines": [],
            "requires_confirmation": True,
            "message": "No readable text detected in the uploaded image(s). Please try clearer photos or enter medicine names manually.",
        }

    cleaned_tokens = clean_text(raw_lines)
    cleaned_text = " ".join(cleaned_tokens)

    if not cleaned_text.strip():
        return {
            "raw_ocr_lines": raw_lines,
            "extracted_medicines": [],
            "requires_confirmation": True,
            "message": "Could not identify medicine text after cleaning. Please enter medicine names manually.",
        }

    extracted = extract_medicines_structured(cleaned_text, all_detections)
    return {
        "raw_ocr_lines": raw_lines,
        "extracted_medicines": extracted,
        "requires_confirmation": True,
        "message": (
            "Please review and confirm the extracted medicine names and strengths before running the safety check."
            if extracted
            else "No medicine names could be confidently extracted. Please enter them manually."
        ),
    }


def _normalize_medicine_inputs(medicines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize and deduplicate confirmed/manual medicine inputs."""
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()

    for item in medicines:
        name = " ".join(str(item["name"]).strip().split())
        if not name:
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)

        strength = item.get("strength")
        cleaned_strength = str(strength).strip() if strength else None

        normalized.append({
            "name": name,
            "us_generic_name": to_us_name(name),
            "strength": cleaned_strength,
        })

    return normalized


def run_safety_check(
    medicines: list[dict[str, Any]],
    input_mode: str,
    user_id: str,
    access_token: str,
) -> dict[str, Any]:
    """
    Run OpenFDA drug info lookup + deterministic pair-wise interaction checking,
    then persist the report in Supabase under the authenticated patient's RLS context.
    """
    normalized_medicines = _normalize_medicine_inputs(medicines)
    medicine_names = [m["name"] for m in normalized_medicines]

    # Fetch FDA label data once per unique medicine
    fda_info_map: dict[str, dict[str, Any]] = {
        name: fetch_fda_drug_info(name)
        for name in medicine_names
    }

    # Build concise FDA summary for API response and storage
    fda_summaries = [
        {
            "query_name": info["query_name"],
            "normalized_us_name": info["normalized_us_name"],
            "found": info["found"],
            "generic_names": info["generic_names"],
            "brand_names": info["brand_names"],
            "indications": info["indications"],
            "warnings": info["warnings"],
        }
        for info in fda_info_map.values()
    ]

    # Deterministic interaction checking (separate from OCR and Groq)
    interactions = check_all_interactions(fda_info_map, medicine_names)

    report_payload = {
        "user_id": user_id,
        "input_mode": input_mode,
        "medicines": normalized_medicines,
        "fda_details": fda_summaries,
        "interactions": interactions,
        "disclaimer": SAFETY_DISCLAIMER,
    }

    supabase = get_supabase(access_token=access_token)
    saved = supabase.table(REPORTS_TABLE).insert(report_payload).execute()

    if not saved.data:
        raise RuntimeError("Failed to persist medicine safety report in Supabase.")

    return saved.data[0]


def list_patient_reports(user_id: str, access_token: str) -> list[dict[str, Any]]:
    """Retrieve all medicine safety reports belonging to the authenticated patient."""
    supabase = get_supabase(access_token=access_token)
    result = (
        supabase.table(REPORTS_TABLE)
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return result.data or []


def get_patient_report(report_id: str, user_id: str, access_token: str) -> dict[str, Any] | None:
    """Retrieve a single medicine safety report belonging to the authenticated patient."""
    supabase = get_supabase(access_token=access_token)
    result = (
        supabase.table(REPORTS_TABLE)
        .select("*")
        .eq("id", report_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None
