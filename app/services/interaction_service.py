"""
Medicine interaction checking service, kept strictly separate from OCR and Groq LLM.
Checks unique medicine pairs deterministically against retrieved OpenFDA drug label text.
"""

from __future__ import annotations

import re
from itertools import combinations
from typing import Any


def make_pairs(medicines: list[str]) -> list[tuple[str, str]]:
    """Create all unique medicine pairs (reused from MediScanner pair_maker)."""
    if not medicines or len(medicines) < 2:
        return []
    return list(combinations(medicines, 2))


def _candidate_search_terms(drug_info: dict[str, Any]) -> list[str]:
    terms = {
        drug_info.get("query_name", "").strip().lower(),
        drug_info.get("normalized_us_name", "").strip().lower(),
    }
    for gname in drug_info.get("generic_names", []):
        if isinstance(gname, str) and gname.strip():
            terms.add(gname.strip().lower())
    return [t for t in terms if len(t) >= 3]


def _find_matching_sentences(text: str, terms: list[str], max_snippets: int = 2) -> list[str]:
    """Return sentences from FDA label text that mention any of the target drug terms."""
    if not text or not terms:
        return []

    sentences = re.split(r"(?<=[.!?])\s+", text)
    matches: list[str] = []

    for sentence in sentences:
        for term in terms:
            if re.search(rf"\b{re.escape(term)}\b", sentence, re.IGNORECASE):
                cleaned = sentence.strip()
                if cleaned and cleaned not in matches:
                    matches.append(cleaned[:400] + ("..." if len(cleaned) > 400 else ""))
                break
        if len(matches) >= max_snippets:
            break

    return matches


def check_pair_interaction_from_fda(
    drug_a_info: dict[str, Any],
    drug_b_info: dict[str, Any],
) -> dict[str, Any]:
    """
    Deterministically check if drug_a and drug_b mention each other in their
    OpenFDA drug_interactions, warnings, or precautions sections.
    """
    name_a = drug_a_info["query_name"]
    name_b = drug_b_info["query_name"]

    if not drug_a_info.get("found") and not drug_b_info.get("found"):
        return {
            "drug_a": name_a,
            "drug_b": name_b,
            "interaction_found": False,
            "severity": "Unknown",
            "description": f"Could not find OpenFDA label data for '{name_a}' or '{name_b}'.",
            "evidence": [],
            "source": "OpenFDA Drug Label",
        }

    terms_a = _candidate_search_terms(drug_a_info)
    terms_b = _candidate_search_terms(drug_b_info)

    evidence: list[str] = []

    # Check A's label for mentions of B (prioritizing drug_interactions section)
    a_interaction_hits = _find_matching_sentences(drug_a_info.get("drug_interactions_text", ""), terms_b)
    a_warning_hits = _find_matching_sentences(
        f"{drug_a_info.get('warnings_text', '')} {drug_a_info.get('precautions_text', '')}",
        terms_b,
    )

    # Check B's label for mentions of A
    b_interaction_hits = _find_matching_sentences(drug_b_info.get("drug_interactions_text", ""), terms_a)
    b_warning_hits = _find_matching_sentences(
        f"{drug_b_info.get('warnings_text', '')} {drug_b_info.get('precautions_text', '')}",
        terms_a,
    )

    for hit in a_interaction_hits + b_interaction_hits:
        evidence.append(f"[FDA Drug Interactions] {hit}")
    for hit in a_warning_hits + b_warning_hits:
        if len(evidence) < 4:
            evidence.append(f"[FDA Warnings/Precautions] {hit}")

    if evidence:
        in_interactions_section = bool(a_interaction_hits or b_interaction_hits)
        severity = "Potential (Listed in FDA Drug Interactions)" if in_interactions_section else "Potential (Listed in FDA Warnings)"
        description = (
            f"OpenFDA label text references a potential interaction or precaution between "
            f"{name_a} and {name_b}. Review the FDA label evidence and consult a doctor or pharmacist."
        )
        return {
            "drug_a": name_a,
            "drug_b": name_b,
            "interaction_found": True,
            "severity": severity,
            "description": description,
            "evidence": evidence,
            "source": "OpenFDA Drug Label",
        }

    missing_note = ""
    if not drug_a_info.get("found") or not drug_b_info.get("found"):
        missing = name_a if not drug_a_info.get("found") else name_b
        missing_note = f" Note: No OpenFDA label was found for '{missing}'."

    return {
        "drug_a": name_a,
        "drug_b": name_b,
        "interaction_found": False,
        "severity": "None detected in FDA labels",
        "description": (
            f"No direct mention between {name_a} and {name_b} was found in the retrieved OpenFDA label sections."
            f"{missing_note} OpenFDA labels are not a complete interaction database."
        ),
        "evidence": [],
        "source": "OpenFDA Drug Label",
    }


def check_all_interactions(fda_info_map: dict[str, dict[str, Any]], medicine_names: list[str]) -> list[dict[str, Any]]:
    """Run deterministic FDA label interaction checks across all unique pairs."""
    pairs = make_pairs(medicine_names)
    return [
        check_pair_interaction_from_fda(fda_info_map[drug_a], fda_info_map[drug_b])
        for drug_a, drug_b in pairs
    ]
