"""
Groq LLM medicine extractor adapted from MediScanner.
Responsible ONLY for structuring and normalizing OCR text into candidate medicines
and explicitly printed strengths. Never guesses dosage/strength or drug interactions.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from app.core.config import GROQ_API_KEY

logger = logging.getLogger(__name__)

MAX_CHARS = 20000
MODEL_NAME = "openai/gpt-oss-20b"
LOW_CONFIDENCE_THRESHOLD = 0.65


def _extract_json_from_text(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else text


def _estimate_ocr_confidence(raw_name: str, ocr_detections: list[dict[str, Any]]) -> float | None:
    """Match an extracted medicine name back to OCR detections to estimate confidence."""
    target = raw_name.lower().strip()
    if not target or not ocr_detections:
        return None

    matched_scores = [
        float(det["confidence"])
        for det in ocr_detections
        if target in det["text"].lower() or any(tok in det["text"].lower() for tok in target.split() if len(tok) > 2)
    ]
    if not matched_scores:
        return None
    return round(min(matched_scores), 4)


def extract_medicines_structured(
    cleaned_text: str,
    ocr_detections: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """
    Use Groq LLM to extract and normalize medicine names and explicitly printed strengths
    from OCR text. Flags uncertain items for patient confirmation.
    """
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured in environment variables.")

    if not cleaned_text or not cleaned_text.strip():
        return []

    from groq import Groq

    client = Groq(api_key=GROQ_API_KEY)
    truncated_text = cleaned_text[:MAX_CHARS]

    prompt = f"""You are analyzing noisy OCR text scanned from medicine packaging/labels.
Extract real medicine/drug names found in the text below and correct obvious OCR spelling errors.

Rules:
- Ignore patient names, doctor names, hospital/company names, addresses, phone numbers, dates, and batch numbers.
- Extract "strength" ONLY if explicitly printed next to or near the medicine (e.g., "500mg", "650mg", "10ml"). If not explicitly printed, set "strength" to null. NEVER guess or invent a dosage or strength.
- Set "uncertain" to true if the OCR text is ambiguous, severely garbled, or you are not confident about the medicine name.
- Respond with ONLY a JSON object in this exact schema, nothing else:
{{
  "medicines": [
    {{
      "raw_name": "text as seen in OCR",
      "normalized_name": "Cleaned Medicine Name",
      "strength": "500mg" or null,
      "uncertain": true or false
    }}
  ]
}}

If no medicines are found, return {{"medicines": []}}.

TEXT:
{truncated_text}
"""

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=4000,
        reasoning_effort="low",
    )

    choice = response.choices[0]
    raw_content = choice.message.content.strip() if choice.message.content else ""
    if not raw_content:
        raise ValueError(f"Groq returned an empty response (finish_reason={choice.finish_reason}).")

    json_text = _extract_json_from_text(raw_content)
    parsed = json.loads(json_text)
    raw_items = parsed.get("medicines", [])

    detections = ocr_detections or []
    results: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    for item in raw_items:
        if isinstance(item, str):
            raw_name = item.strip()
            normalized_name = raw_name
            strength = None
            llm_uncertain = True
        elif isinstance(item, dict):
            raw_name = str(item.get("raw_name") or item.get("normalized_name") or "").strip()
            normalized_name = str(item.get("normalized_name") or raw_name).strip()
            raw_strength = item.get("strength")
            strength = str(raw_strength).strip() if raw_strength else None
            llm_uncertain = bool(item.get("uncertain", False))
        else:
            continue

        if not normalized_name:
            continue

        dedupe_key = f"{normalized_name.lower()}::{(strength or '').lower()}"
        if dedupe_key in seen_names:
            continue
        seen_names.add(dedupe_key)

        ocr_conf = _estimate_ocr_confidence(raw_name, detections)
        needs_confirmation = llm_uncertain or ocr_conf is None or ocr_conf < LOW_CONFIDENCE_THRESHOLD

        results.append({
            "raw_name": raw_name,
            "normalized_name": normalized_name,
            "strength": strength,
            "ocr_confidence": ocr_conf,
            "needs_confirmation": needs_confirmation,
        })

    return results
