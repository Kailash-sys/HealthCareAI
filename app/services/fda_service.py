"""
OpenFDA Drug Label service adapted from MediScanner.
Uses httpx to retrieve official FDA drug label metadata and safety sections.
Does NOT use an LLM to invent or interpret drug interactions.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import OPENFDA_API_KEY

logger = logging.getLogger(__name__)

OPENFDA_LABEL_URL = "https://api.fda.gov/drug/label.json"

# Indian / Commonwealth generic name -> US / FDA generic name
INDIAN_TO_US_NAME: dict[str, str] = {
    "paracetamol": "acetaminophen",
    "salbutamol": "albuterol",
    "frusemide": "furosemide",
    "adrenaline": "epinephrine",
    "amoxycillin": "amoxicillin",
    "diclofenac sodium": "diclofenac",
    "chlorpheniramine maleate": "chlorpheniramine",
    "noradrenaline": "norepinephrine",
    "pethidine": "meperidine",
    "isoprenaline": "isoproterenol",
}


def to_us_name(drug_name: str) -> str:
    """Normalize common Indian/Commonwealth drug names to US FDA generic names."""
    cleaned = drug_name.lower().strip()
    return INDIAN_TO_US_NAME.get(cleaned, drug_name.strip())


def _truncate_text(text: str | None, max_len: int = 600) -> str | None:
    if not text:
        return None
    if len(text) <= max_len:
        return text
    return text[:max_len].rstrip() + "..."


def _query_openfda(search_expr: str) -> dict[str, Any] | None:
    params: dict[str, Any] = {"search": search_expr, "limit": 1}
    if OPENFDA_API_KEY:
        params["api_key"] = OPENFDA_API_KEY

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(OPENFDA_LABEL_URL, params=params)
    except httpx.HTTPError as exc:
        logger.warning("OpenFDA request failed for %s: %s", search_expr, exc)
        return None

    if resp.status_code != 200:
        return None

    results = resp.json().get("results", [])
    return results[0] if results else None


def fetch_fda_drug_info(drug_name: str) -> dict[str, Any]:
    """
    Retrieve FDA drug label information for a medicine name.
    Tries generic_name first, then falls back to brand_name.
    """
    us_name = to_us_name(drug_name)
    safe_term = us_name.replace('"', "").strip()

    label = _query_openfda(f'openfda.generic_name:"{safe_term}"')
    if label is None:
        label = _query_openfda(f'openfda.brand_name:"{safe_term}"')

    if label is None:
        return {
            "query_name": drug_name,
            "normalized_us_name": us_name,
            "found": False,
            "generic_names": [],
            "brand_names": [],
            "indications": None,
            "warnings": None,
            "drug_interactions_text": "",
            "warnings_text": "",
            "precautions_text": "",
        }

    openfda = label.get("openfda", {})
    indications_full = " ".join(label.get("indications_and_usage", []))
    warnings_full = " ".join(label.get("warnings", []))
    precautions_full = " ".join(label.get("precautions", []))
    interactions_full = " ".join(label.get("drug_interactions", []))

    return {
        "query_name": drug_name,
        "normalized_us_name": us_name,
        "found": True,
        "generic_names": openfda.get("generic_name", [])[:5],
        "brand_names": openfda.get("brand_name", [])[:5],
        "indications": _truncate_text(indications_full),
        "warnings": _truncate_text(warnings_full or precautions_full),
        "drug_interactions_text": interactions_full,
        "warnings_text": warnings_full,
        "precautions_text": precautions_full,
    }
