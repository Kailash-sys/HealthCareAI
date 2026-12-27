"""External medicine data source clients (RxNorm + openFDA) with async HTTP, caching, and retries."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

from app.core.config import MEDICINE_API_TIMEOUT, OPENFDA_API_KEY, OPENFDA_URL, RXNORM_URL

logger = logging.getLogger(__name__)

# Indian / British spellings -> US names used on FDA labels
ALIASES: dict[str, str] = {
    "paracetamol": "acetaminophen",
    "amoxycillin": "amoxicillin",
    "salbutamol": "albuterol",
    "levosalbutamol": "levalbuterol",
    "clavulanic acid": "clavulanate",
    "adrenaline": "epinephrine",
    "noradrenaline": "norepinephrine",
    "frusemide": "furosemide",
    "lignocaine": "lidocaine",
    "diclofenac sodium": "diclofenac",
    "chlorpheniramine maleate": "chlorpheniramine",
    "pethidine": "meperidine",
    "isoprenaline": "isoproterenol",
}

CACHE_TTL_SECONDS = 900  # 15 minutes
MAX_CACHE_ENTRIES = 500
TRANSIENT_STATUS_CODES = {429, 502, 503, 504}

_cache: dict[tuple[str, tuple[tuple[str, str], ...]], tuple[float, dict[str, Any] | None]] = {}


class SourceRequestError(Exception):
    """Raised when an external regulatory source fails after retries."""


def clear_cache() -> None:
    """Clear the in-memory source response cache."""
    _cache.clear()


async def get_json(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, Any],
    retries: int = 1,
) -> dict[str, Any] | None:
    """
    Async GET with bounded TTL cache and transient retry.
    Returns None on 404 (not found). Raises SourceRequestError on network/server failure.
    """
    str_params = {str(k): str(v) for k, v in params.items() if v is not None}
    key = (url, tuple(sorted(str_params.items())))

    cached = _cache.get(key)
    if cached is not None:
        ts, data = cached
        if (time.monotonic() - ts) < CACHE_TTL_SECONDS:
            return data
        _cache.pop(key, None)

    request_params = dict(str_params)
    if url == OPENFDA_URL and OPENFDA_API_KEY:
        request_params["api_key"] = OPENFDA_API_KEY

    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = await client.get(url, params=request_params)
            if resp.status_code == 404:
                data = None
                break
            if resp.status_code in TRANSIENT_STATUS_CODES and attempt < retries:
                await asyncio.sleep(0.4 * (attempt + 1))
                continue
            resp.raise_for_status()
            data = resp.json()
            break
        except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError, ValueError) as exc:
            last_exc = exc
            if attempt < retries and isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
                await asyncio.sleep(0.4 * (attempt + 1))
                continue
            logger.warning("Source request failed for %s: %s", url, type(exc).__name__)
            raise SourceRequestError(f"External source error ({type(exc).__name__})") from exc
    else:
        raise SourceRequestError("External source failed after retries") from last_exc

    if len(_cache) >= MAX_CACHE_ENTRIES:
        _cache.clear()
    _cache[key] = (time.monotonic(), data)
    return data


async def us_name(client: httpx.AsyncClient, name: str) -> str:
    """Map an ingredient name to its US name: alias table first, then RxNorm."""
    cleaned = " ".join((name or "").lower().split())
    if not cleaned:
        return cleaned
    if cleaned in ALIASES:
        return ALIASES[cleaned]
    try:
        found = await get_json(client, f"{RXNORM_URL}/rxcui.json", {"name": cleaned, "search": "2"})
        ids = (found or {}).get("idGroup", {}).get("rxnormId")
        if not ids:
            return cleaned
        data = await get_json(
            client,
            f"{RXNORM_URL}/rxcui/{ids[0]}/property.json",
            {"propName": "RxNorm Name"},
        )
        prop_val = data["propConceptGroup"]["propConcept"][0]["propValue"]
        return str(prop_val).lower().strip() or cleaned
    except (SourceRequestError, KeyError, IndexError, TypeError, ValueError):
        return cleaned


def _sanitize_fda_term(term: str) -> str:
    return (term or "").replace('"', "").replace("\\", "").strip()


async def find_labels_by_brand(
    client: httpx.AsyncClient,
    brand_name: str,
    routes: set[str] | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Search openFDA specifically by brand_name (and optionally filter by route)."""
    safe = _sanitize_fda_term(brand_name)
    if not safe:
        return []
    data = await get_json(
        client,
        OPENFDA_URL,
        {"search": f'openfda.brand_name:"{safe}"', "limit": str(limit)},
    )
    results = (data or {}).get("results", [])
    if not isinstance(results, list):
        return []
    if not routes:
        return results
    filtered = [
        lbl for lbl in results
        if routes & set((lbl.get("openfda") or {}).get("route", []))
    ]
    return filtered or results


async def find_labels_by_ingredients(
    client: httpx.AsyncClient,
    ingredients: list[str],
    routes: set[str] | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """
    Find openFDA labels that match all given ingredients without extra/missing ingredients,
    respecting route when specified.
    """
    clauses: list[str] = []
    clean_ings = [_sanitize_fda_term(i) for i in ingredients if _sanitize_fda_term(i)]
    if not clean_ings:
        return []

    for ing in clean_ings:
        clauses.append(
            f'(openfda.generic_name:"{ing}" openfda.substance_name:"{ing}" openfda.brand_name:"{ing}")'
        )
    data = await get_json(
        client,
        OPENFDA_URL,
        {"search": " AND ".join(clauses), "limit": str(limit)},
    )
    matches: list[dict[str, Any]] = []
    for label in (data or {}).get("results", []):
        meta = label.get("openfda", {}) or {}
        substances = meta.get("substance_name", [])
        if substances and len(substances) != len(clean_ings):
            continue  # skip labels with extra or missing ingredients
        if routes:
            label_routes = set(meta.get("route", []))
            if label_routes and not (routes & label_routes):
                continue
        matches.append(label)
    matches.sort(key=len, reverse=True)
    return matches


async def find_label_by_set_id(client: httpx.AsyncClient, set_id: str) -> dict[str, Any] | None:
    """Fetch a single openFDA drug label by set_id."""
    safe = _sanitize_fda_term(set_id)
    if not safe:
        return None
    data = await get_json(client, OPENFDA_URL, {"search": f'set_id:"{safe}"', "limit": "1"})
    results = (data or {}).get("results", [])
    return results[0] if results else None


def create_async_client() -> httpx.AsyncClient:
    """Create a configured httpx.AsyncClient for medicine knowledge queries."""
    return httpx.AsyncClient(timeout=MEDICINE_API_TIMEOUT)
