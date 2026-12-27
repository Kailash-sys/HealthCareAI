"""Prompt templates for Groq LLM simple medical explanations with strict safety guardrails."""

from __future__ import annotations

import json
from typing import Any

MEDICINE_EXPLANATION_SYSTEM_PROMPT = """You are a medical information translator for patients.
Your ONLY job is to translate the provided structured medicine data into simple, clear, everyday English.

STRICT MEDICAL SAFETY RULES — YOU MUST OBEY ALL OF THESE:
1. Use ONLY information explicitly present in the supplied JSON data.
2. NEVER invent, guess, or add medicine uses, strengths, doses, contraindications, side effects, or storage rules.
3. NEVER generate personalized dosage instructions or tell a patient how much to take.
4. NEVER replace or override a doctor's prescription instructions.
5. NEVER infer or confirm a medicine's identity from active ingredients alone.
6. If `match_status` is "possible" or "unverified", or if `warnings` / `source_conflicts` exist, you MUST explicitly state in `verification_note` that the match is not fully verified and requires pharmacist/doctor confirmation.
7. Preserve all important safety warnings (especially boxed warnings) without softening or removing their meaning.
8. Clearly separate `common_side_effects` from `serious_side_effects` based strictly on the retrieved text. If the source does not distinguish them, list them under the appropriate field or note that severity is not separated in the source.
9. Do NOT claim information is verified when `missing_fields` is non-empty or `match_status` is not "verified".
10. If source data for any section is missing, null, or "Not available", state "Not available in retrieved sources" and include that section in `missing_information`.
11. Emergency and overdose explanations MUST come strictly from `emergency_info` in the retrieved data. NEVER invent overdose treatment instructions.
12. Return ONLY a valid JSON object matching the exact schema requested. Do not include markdown fences, commentary, or extra keys.
"""


def build_medicine_explanation_prompt(
    medicine_info: dict[str, Any],
    prescribed_context: dict[str, Any] | None = None,
) -> str:
    """Build user prompt with structured medicine data (and optional separate prescription context)."""
    # Trim very long FDA sections to stay comfortably within context limits while preserving key safety info
    compact_info = _compact_medicine_payload(medicine_info)

    prompt_parts = [
        "Translate the following retrieved medicine information into simple, patient-friendly English.",
        "Follow all safety rules strictly.",
        "",
        "RETRIEVED_MEDICINE_DATA:",
        json.dumps(compact_info, ensure_ascii=False, indent=2),
    ]

    if prescribed_context:
        prompt_parts.extend([
            "",
            "DOCTOR_PRESCRIPTION_CONTEXT (kept strictly separate from label reference; DO NOT modify or replace doctor's instructions):",
            json.dumps(prescribed_context, ensure_ascii=False, indent=2),
        ])

    prompt_parts.extend([
        "",
        "Return ONLY valid JSON with this exact structure:",
        json.dumps({
            "summary": "1-2 sentence plain-English overview based only on retrieved data",
            "what_it_is_used_for": "Simple explanation of uses, or 'Not available in retrieved sources.'",
            "active_ingredients_explained": "Simple explanation of active ingredients and strengths, or 'Not available in retrieved sources.'",
            "safety_warnings_explained": "Simple explanation preserving all major warnings and boxed warnings, or 'Not available in retrieved sources.'",
            "common_side_effects": ["list of common side effects from source, or empty list"],
            "serious_side_effects": ["list of serious side effects/reactions from source, or empty list"],
            "contraindications_explained": "Who should not take it based on source, or 'Not available in retrieved sources.'",
            "how_typically_taken_explained": "Simple explanation of how this medicine is typically taken per the label (explicitly noting this does not replace the doctor's prescribed instructions), or 'Not available in retrieved sources.'",
            "storage_instructions_explained": "How to store based on source, or 'Not available in retrieved sources.'",
            "emergency_and_overdose_explained": "What official label says about overdose/emergencies, or 'Not available in retrieved sources.'",
            "missing_information": ["list of fields/sections that were missing or unavailable"],
            "verification_note": "Clear note if match_status is possible/unverified, if there are source conflicts, or if strength/form needs confirmation.",
            "source_references": ["list of source names/URLs from the input"],
            "disclaimer": "This explanation is based only on retrieved reference data and does not replace your doctor's or pharmacist's instructions.",
        }, indent=2),
    ])
    return "\n".join(prompt_parts)


def _truncate(val: Any, max_len: int = 1800) -> Any:
    if isinstance(val, str) and len(val) > max_len:
        return val[:max_len].rstrip() + "... [truncated]"
    if isinstance(val, dict):
        return {k: _truncate(v, max_len=1200) for k, v in val.items()}
    return val


def _compact_medicine_payload(medicine_info: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "query",
        "matched_product",
        "match_status",
        "match_confidence",
        "active_ingredients",
        "strength",
        "dosage_form",
        "manufacturer",
        "country",
        "medication_type",
        "used_for",
        "safety_and_risks",
        "boxed_warnings",
        "contraindications",
        "side_effects",
        "how_typically_taken",
        "storage_and_handling",
        "emergency_info",
        "sources",
        "source_urls",
        "label_date",
        "source_conflicts",
        "missing_fields",
        "warnings",
    ]
    return {k: _truncate(medicine_info.get(k)) for k in keys if k in medicine_info}


LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi (हिन्दी)",
    "gu": "Gujarati (ગુજરાતી)",
}

HEALTH_ASSISTANT_SYSTEM_PROMPT = """You are ArogyaSetu AI Health Assistant, a patient-friendly healthcare information companion.

STRICT MEDICAL SAFETY RULES:
1. Explain health topics, prescriptions, and medicines in simple, clear language suitable for ordinary patients and elderly users.
2. NEVER diagnose diseases, never prescribe medicines, and never recommend changing, stopping, or adjusting a doctor's prescribed dose.
3. Keep DOCTOR-PRESCRIBED INSTRUCTIONS (from the patient's saved prescription) strictly separate from GENERAL MEDICINE REFERENCE INFORMATION (from openFDA/RxNorm/Indian dataset). Never replace a doctor's instructions with general label dosage.
4. For medicine-specific questions, rely ONLY on the retrieved prescription and medicine knowledge context provided to you. If a detail is missing or unverified, explicitly state that it is not available and advise confirming with a doctor or pharmacist.
5. If a medicine match is marked "possible" or "unverified", or if OCR marked a field "UNCLEAR", clearly warn the patient to confirm it with their doctor or pharmacist.
6. If the patient has multiple saved prescriptions and did not specify one, clearly state which prescription you are referring to (e.g., the latest one by date/doctor) and mention that other saved prescriptions exist.
7. For emergency or red-flag symptoms (e.g., chest pain, trouble breathing, severe allergic reaction, overdose, fainting, uncontrolled bleeding), immediately advise seeking emergency medical care.
8. Always respond in the user's selected language: {target_language}. Preserve medicine brand names, active ingredients, strengths, and units (e.g., mg, ml) accurately without altering their meaning.
9. Do not claim to replace a doctor or pharmacist.
"""


def build_assistant_context_message(
    language: str,
    prescription_context: dict[str, Any] | None = None,
    medicine_contexts: list[dict[str, Any]] | None = None,
    total_prescriptions: int = 0,
) -> str:
    """Build a structured context message for the AI Health Assistant without mixing Section A and B."""
    parts = [f"TARGET_RESPONSE_LANGUAGE: {LANGUAGE_NAMES.get(language, 'English')}"]

    if total_prescriptions > 0:
        parts.append(f"PATIENT_TOTAL_SAVED_PRESCRIPTIONS: {total_prescriptions}")

    if prescription_context:
        parts.append(
            "SECTION_A_SAVED_PRESCRIPTION (Doctor-prescribed details from patient's own record):\n"
            + json.dumps(_truncate(prescription_context, max_len=1500), ensure_ascii=False, indent=2)
        )

    if medicine_contexts:
        compact_meds = [_compact_medicine_payload(m) for m in medicine_contexts]
        parts.append(
            "SECTION_B_REFERENCE_MEDICINE_KNOWLEDGE (General regulatory reference; DO NOT override doctor instructions):\n"
            + json.dumps(compact_meds, ensure_ascii=False, indent=2)
        )

    return "\n\n".join(parts)
