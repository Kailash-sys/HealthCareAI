"""Indian brand name -> composition lookup integrated from Medicine Knowledge Service."""

from __future__ import annotations

import csv
import logging
import re
from functools import lru_cache
from typing import Any

from app.core.config import INDIAN_MEDICINE_DATA_FILE

logger = logging.getLogger(__name__)

DOSAGE_FORM_KEYWORDS = [
    ("eye drop", "eye drop"),
    ("eye ointment", "eye ointment"),
    ("ear drop", "ear drop"),
    ("nasal spray", "nasal spray"),
    ("nasal drop", "nasal drop"),
    ("tablet", "tablet"),
    ("tab", "tablet"),
    ("capsule", "capsule"),
    ("cap", "capsule"),
    ("syrup", "syrup"),
    ("suspension", "suspension"),
    ("injection", "injection"),
    ("infusion", "infusion"),
    ("inhaler", "inhaler"),
    ("respule", "respule"),
    ("rotacap", "rotacap"),
    ("cream", "cream"),
    ("ointment", "ointment"),
    ("gel", "gel"),
    ("lotion", "lotion"),
    ("drops", "drops"),
    ("powder", "powder"),
    ("solution", "solution"),
]


def norm(text: str) -> str:
    """Normalize whitespace and casing for consistent matching."""
    return " ".join((text or "").lower().split())


@lru_cache(maxsize=1)
def load() -> list[dict[str, Any]]:
    """Load Indian medicine dataset from CSV. Returns empty list with warning if missing."""
    if not INDIAN_MEDICINE_DATA_FILE.exists():
        logger.warning("Indian medicine dataset not found at %s", INDIAN_MEDICINE_DATA_FILE)
        return []

    rows: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, tuple[str, ...], str]] = set()
    with INDIAN_MEDICINE_DATA_FILE.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            name = (r.get("name") or "").strip()
            if not name:
                continue
            parts = [r.get("short_composition1", ""), r.get("short_composition2", "")]
            composition = [p.strip() for p in parts if p and p.strip()]
            manufacturer = (r.get("manufacturer_name") or "").strip()
            dedupe_key = (norm(name), tuple(norm(c) for c in composition), norm(manufacturer))
            if dedupe_key in seen_keys:
                continue
            seen_keys.add(dedupe_key)
            rows.append({
                "key": norm(name),
                "name": name,
                "composition": composition,
                "manufacturer": manufacturer,
                "country": "India",
                "discontinued": (r.get("Is_discontinued") or "").strip().upper() == "TRUE",
                "type": (r.get("type") or "").strip(),
                "pack_size_label": (r.get("pack_size_label") or "").strip(),
            })
    return rows


def ingredient_name(composition: str) -> str:
    """Extract ingredient name from composition string, e.g. 'Amoxycillin (500mg)' -> 'amoxycillin'."""
    return norm(re.sub(r"\s*\([^()]*\)\s*$", "", composition or ""))


def extract_strength_tokens(text: str) -> list[str]:
    """Extract normalized strength tokens such as '500mg', '0.4mg', '5ml', '100iu'."""
    if not text:
        return []
    matches = re.findall(
        r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|gm|ml|iu|%|w/v|w/w)(?:/\d*(?:\.\d+)?\s*(?:mg|mcg|ml|g))?\b",
        text,
        flags=re.IGNORECASE,
    )
    normalized: list[str] = []
    for m in matches:
        token = re.sub(r"\s+", "", m.lower())
        if token not in normalized:
            normalized.append(token)
    return normalized


def extract_dosage_form(text: str) -> str | None:
    """Detect a dosage form keyword from a product name or description."""
    lowered = norm(text)
    if not lowered:
        return None
    for keyword, canonical in DOSAGE_FORM_KEYWORDS:
        if re.search(rf"\b{re.escape(keyword)}s?\b", lowered):
            return canonical
    return None


def strip_strength_and_form(query: str) -> str:
    """Strip trailing strength or dosage form words to help fallback brand matching."""
    cleaned = norm(query)
    cleaned = re.sub(
        r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|gm|ml|iu|%)\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    for keyword, _ in DOSAGE_FORM_KEYWORDS:
        cleaned = re.sub(rf"\b{re.escape(keyword)}s?\b", "", cleaned, flags=re.IGNORECASE)
    return norm(cleaned)


def search(query: str, limit: int = 10) -> list[dict[str, Any]]:
    """
    Search Indian dataset:
    1. Exact normalized product name match
    2. Whole-word prefix match (e.g. 'urimax d' -> 'urimax d tablet mr')
    3. Any prefix match
    """
    q = norm(query)
    if not q:
        return []
    rows = load()
    for test in (
        lambda k: k == q,
        lambda k: k.startswith(q + " "),
        lambda k: k.startswith(q),
    ):
        found = [r for r in rows if test(r["key"])]
        if found:
            found.sort(key=lambda r: (r["discontinued"], len(r["key"])))
            return found[:limit]
    return []
