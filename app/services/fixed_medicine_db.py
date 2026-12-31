"""
Fixed Medicine Knowledge Database loader (`data/medicine_database.csv`).

Reads directly from `data/medicine_database.csv` (no stale in-memory cache) so any
newly added or edited CSV records are immediately available without restarting.
"""

from __future__ import annotations

import csv
import logging
import re
from typing import Any

from app.core.config import FIXED_MEDICINE_DATABASE_FILE
from app.services import medicine_dataset

logger = logging.getLogger(__name__)

VALID_STATUSES = {"verified", "partially_verified", "needs_verification"}


def _norm(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


def _split_semicolon(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [part.strip() for part in str(raw).split(";") if part.strip()]


def load_fixed_database() -> list[dict[str, Any]]:
    """
    Read all medicine records directly from `data/medicine_database.csv`.
    Never serves stale cached rows.
    """
    if not FIXED_MEDICINE_DATABASE_FILE.exists():
        logger.warning("Fixed medicine database not found at %s", FIXED_MEDICINE_DATABASE_FILE)
        return []

    records: list[dict[str, Any]] = []
    with FIXED_MEDICINE_DATABASE_FILE.open(encoding="utf-8-sig", newline="") as f:
        for idx, row in enumerate(csv.DictReader(f), start=1):
            med_id = (row.get("medicine_id") or "").strip() or f"CSV-{idx:03d}"
            med_name = (row.get("medicine_name") or "").strip()
            if not med_name:
                continue

            raw_status = _norm(row.get("verification_status") or "")
            ver_status = raw_status if raw_status in VALID_STATUSES else "needs_verification"

            active_ing_raw = (row.get("active_ingredient") or "").strip() or None
            source_url_raw = (row.get("source_url") or "").strip() or None

            records.append({
                "medicine_id": med_id,
                "medicine_name": med_name,
                "manufacturer": (row.get("manufacturer") or "").strip() or None,
                "active_ingredient": active_ing_raw,
                "active_ingredients_list": _split_semicolon(active_ing_raw),
                "strength": (row.get("strength") or "").strip() or None,
                "dosage_form": (row.get("dosage_form") or "").strip() or None,
                "typical_dosage": (row.get("typical_dosage") or "").strip() or None,
                "how_typically_taken": (row.get("how_typically_taken") or "").strip() or None,
                "usage": (row.get("usage") or "").strip() or None,
                "emergency_info": (row.get("emergency_info") or "").strip() or None,
                "storage_and_handling": (row.get("storage_and_handling") or "").strip() or None,
                "safety_warnings": (row.get("safety_warnings") or "").strip() or None,
                "common_side_effects": (row.get("common_side_effects") or "").strip() or None,
                "overdose_information": (row.get("overdose_information") or "").strip() or None,
                "source_name": (row.get("source_name") or "").strip() or None,
                "source_url": source_url_raw,
                "source_urls_list": _split_semicolon(source_url_raw),
                "verification_status": ver_status,
            })
    return records


def find_fixed_medicine(query: str) -> dict[str, Any] | None:
    """
    Search fixed CSV by:
    1. Exact `medicine_id` or `medicine_name` (case-insensitive, normalized spaces)
    2. Stripped strength/dosage-form match (e.g., 'Tab. Augmentin 625' -> 'Augmentin')
    3. Whole-word brand prefix match (e.g., 'Pan-D Capsule' -> 'Pan-D')
    """
    q = _norm(query)
    if not q:
        return None

    records = load_fixed_database()
    if not records:
        return None

    # 1. Exact match on medicine_id or medicine_name
    for rec in records:
        if _norm(rec["medicine_id"]) == q or _norm(rec["medicine_name"]) == q:
            return dict(rec)

    # 2. Strip common prescription prefixes (Tab., Cap., Syp., Inj.) + strength/form
    q_clean = re.sub(r"^(?:tab\.?|tablet|cap\.?|capsule|syp\.?|syrup|inj\.?|injection)\s+", "", q)
    q_stripped = medicine_dataset.strip_strength_and_form(q_clean)

    for rec in records:
        name_norm = _norm(rec["medicine_name"])
        if q_clean == name_norm or (q_stripped and q_stripped == name_norm):
            return dict(rec)

    # 3. Whole-word prefix match (longest name first to avoid partial collisions)
    sorted_recs = sorted(records, key=lambda r: len(r["medicine_name"]), reverse=True)
    for rec in sorted_recs:
        name_norm = _norm(rec["medicine_name"])
        if q_clean.startswith(name_norm + " ") or q_stripped.startswith(name_norm + " "):
            return dict(rec)

    return None
