"""
Integrated Medicine Knowledge Service.

Combines:
1. Local Indian Medicine Dataset (brand -> composition, strength, manufacturer, discontinued status)
2. RxNorm REST API + alias table (Indian/Commonwealth -> US generic name mapping)
3. openFDA Drug Label API (clinical sections, warnings, contraindications, side effects, storage, overdose)
4. Optional Groq LLM simple-language explanation (with strict safety guardrails)

Enforces strict product-identity verification: never silently equates different brand products
solely because their active ingredients match, and never merges clinical data across products.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from app.core.config import OPENFDA_URL
from app.schemas.medicine_knowledge import (
    MedicineKnowledgeResponse,
    ProductCandidate,
    SourceConflict,
    SourceRecord,
)
from app.services import fixed_medicine_db, medicine_dataset, medicine_sources
from app.services.groq_service import generate_medicine_explanation

logger = logging.getLogger(__name__)

NA = "Not available"
ORAL_ROUTES = {"ORAL"}

FORMS_TO_ROUTES: list[tuple[tuple[str, ...], set[str]]] = [
    (("eye drop", "eye ointment"), {"OPHTHALMIC"}),
    (("ear drop",), {"AURICULAR (OTIC)"}),
    (("nasal",), {"NASAL"}),
    (("inhaler", "respule", "rotacap"), {"RESPIRATORY (INHALATION)"}),
    (("injection", "infusion"), {"INTRAVENOUS", "INTRAMUSCULAR", "SUBCUTANEOUS"}),
    (("cream", "ointment", "gel", "lotion"), {"TOPICAL"}),
    (("tablet", "capsule", "syrup", "suspension", "oral"), ORAL_ROUTES),
]


class MedicineNotFoundError(Exception):
    """Raised when no matching medicine record is found in any configured source."""


class MedicineSourceUnavailableError(Exception):
    """Raised when external sources cannot be reached and no local match exists."""


def _routes_for_text(text: str) -> set[str] | None:
    lowered = (text or "").lower()
    return next((routes for words, routes in FORMS_TO_ROUTES if any(w in lowered for w in words)), None)


def _clean_list_field(label: dict[str, Any], *keys: str) -> list[str]:
    items: list[str] = []
    for key in keys:
        val = label.get(key)
        if isinstance(val, list):
            for entry in val:
                text = " ".join(str(entry).split()).strip()
                if text and text not in items:
                    items.append(text)
        elif isinstance(val, str):
            text = " ".join(val.split()).strip()
            if text and text not in items:
                items.append(text)
    return items


def _join_field(label: dict[str, Any], *keys: str) -> str | None:
    items = _clean_list_field(label, *keys)
    return "\n".join(items) if items else None


def _clean_openfda_list(openfda: dict[str, Any], key: str) -> list[str]:
    val = openfda.get(key)
    if not isinstance(val, list):
        return []
    return list(dict.fromkeys(str(x).strip() for x in val if str(x).strip()))


def _extract_emergency_info(label: dict[str, Any]) -> str | None:
    parts = _clean_list_field(label, "overdosage", "keep_out_of_reach_of_children")
    return "\n".join(parts) if parts else None


def _candidate_from_dataset(row: dict[str, Any]) -> ProductCandidate:
    comp = row.get("composition") or []
    strengths = medicine_dataset.extract_strength_tokens(" ".join(comp) + " " + row.get("name", ""))
    return ProductCandidate(
        product_name=row.get("name", ""),
        composition=comp,
        strength=strengths,
        dosage_form=medicine_dataset.extract_dosage_form(row.get("name", "")),
        manufacturer=row.get("manufacturer") or None,
        country=row.get("country") or "India",
        source="Indian Medicine Dataset",
        discontinued=bool(row.get("discontinued", False)),
    )


def _candidate_from_openfda(label: dict[str, Any]) -> ProductCandidate:
    openfda = label.get("openfda", {}) or {}
    brands = _clean_openfda_list(openfda, "brand_name")
    generics = _clean_openfda_list(openfda, "generic_name")
    manufacturers = _clean_openfda_list(openfda, "manufacturer_name")
    routes = _clean_openfda_list(openfda, "route")
    strengths = medicine_dataset.extract_strength_tokens(
        " ".join(_clean_list_field(label, "dosage_forms_and_strengths", "active_ingredient"))
    )
    return ProductCandidate(
        product_name=brands[0] if brands else (generics[0] if generics else "Unknown FDA Label"),
        composition=_clean_openfda_list(openfda, "substance_name") or generics,
        strength=strengths,
        dosage_form=routes[0] if routes else None,
        manufacturer=manufacturers[0] if manufacturers else None,
        country="US",
        source="openFDA",
        set_id=str(label.get("set_id") or "") or None,
    )


def _pick_dataset_match(
    rows: list[dict[str, Any]],
    cleaned_query: str,
) -> tuple[dict[str, Any] | None, list[ProductCandidate], list[str]]:
    """
    Determine if Indian dataset results represent a single unambiguous product
    or multiple distinct products/compositions.
    """
    if not rows:
        return None, [], []

    q_norm = medicine_dataset.norm(cleaned_query)
    exact_matches = [r for r in rows if r["key"] == q_norm]
    if len(exact_matches) == 1:
        return exact_matches[0], [_candidate_from_dataset(exact_matches[0])], []

    # Group by distinct composition + dosage form
    unique_sigs: dict[tuple[tuple[str, ...], str | None], dict[str, Any]] = {}
    for r in rows:
        sig = (
            tuple(medicine_dataset.norm(c) for c in r.get("composition", [])),
            medicine_dataset.extract_dosage_form(r.get("name", "")),
        )
        if sig not in unique_sigs:
            unique_sigs[sig] = r

    if len(unique_sigs) == 1:
        chosen = exact_matches[0] if exact_matches else rows[0]
        candidates = [_candidate_from_dataset(r) for r in rows[:5]]
        return chosen, candidates, []

    # Multiple distinct compositions/forms matched (e.g. "Dolo" -> Dolo 500, Dolo 650, Dolo-250)
    candidates = [_candidate_from_dataset(r) for r in list(unique_sigs.values())[:10]]
    warning = (
        f"Multiple distinct products or compositions match '{cleaned_query}'. "
        "Please specify the exact brand name and strength; clinical data was not merged."
    )
    return None, candidates, [warning]


def _check_strength_and_form(
    expected_strengths: list[str],
    expected_form: str | None,
    label_strengths: list[str],
    label_routes: list[str],
    label_text_for_form: str,
    product_strengths: list[str],
) -> tuple[list[str], list[SourceConflict]]:
    """Verify strength and dosage form consistency across query, Indian dataset, and openFDA label."""
    warnings: list[str] = []
    conflicts: list[SourceConflict] = []

    if expected_strengths:
        available_strengths = set(product_strengths) | set(label_strengths)
        if available_strengths and not any(s in available_strengths for s in expected_strengths):
            msg = (
                f"Requested/prescribed strength ({', '.join(expected_strengths)}) does not match "
                f"retrieved product strength ({', '.join(sorted(available_strengths))})."
            )
            warnings.append(msg)
            conflicts.append(SourceConflict(
                field="strength",
                details=msg,
                values_by_source={
                    "query_or_prescription": expected_strengths,
                    "retrieved_product": sorted(available_strengths),
                },
            ))

    if expected_form:
        expected_routes = _routes_for_text(expected_form)
        if expected_routes and label_routes:
            if not (expected_routes & set(label_routes)):
                msg = (
                    f"Requested/prescribed dosage form '{expected_form}' may not match "
                    f"retrieved label route ({', '.join(label_routes)})."
                )
                warnings.append(msg)
                conflicts.append(SourceConflict(
                    field="dosage_form",
                    details=msg,
                    values_by_source={
                        "query_or_prescription": expected_form,
                        "openFDA": label_routes,
                    },
                ))
        elif label_text_for_form:
            detected_label_form = medicine_dataset.extract_dosage_form(label_text_for_form)
            if detected_label_form and detected_label_form != expected_form:
                msg = (
                    f"Requested dosage form '{expected_form}' differs from "
                    f"retrieved label form '{detected_label_form}'."
                )
                warnings.append(msg)
                conflicts.append(SourceConflict(
                    field="dosage_form",
                    details=msg,
                    values_by_source={
                        "query_or_prescription": expected_form,
                        "openFDA": detected_label_form,
                    },
                ))

    return warnings, conflicts


def _build_missing_fields(data: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    check_keys = [
        "matched_product",
        "active_ingredients",
        "strength",
        "dosage_form",
        "used_for",
        "boxed_warnings",
        "contraindications",
        "side_effects",
        "how_typically_taken",
        "storage_and_handling",
        "emergency_info",
        "medication_type",
        "label_date",
    ]
    for key in check_keys:
        val = data.get(key)
        if val is None or val == "" or val == [] or val == NA:
            missing.append(key)
    return missing


async def get_medicine_information_async(
    medicine_name: str,
    set_id: str | None = None,
    expected_strength: str | None = None,
    expected_dosage_form: str | None = None,
    include_explanation: bool = False,
    client: httpx.AsyncClient | None = None,
) -> MedicineKnowledgeResponse:
    """
    Retrieve standardized medicine knowledge from Indian dataset, RxNorm, and openFDA,
    with strict product-identity verification and optional Groq simple explanation.
    """
    cleaned_query = " ".join((medicine_name or "").strip().split())
    if not cleaned_query:
        raise MedicineNotFoundError("Medicine name must not be empty.")

    # Priority 1: Search the curated fixed CSV database (`data/medicine_database.csv`)
    if not (set_id and set_id.strip()):
        fixed_rec = fixed_medicine_db.find_fixed_medicine(cleaned_query)
        if fixed_rec is not None:
            return await _assemble_fixed_csv_response(
                query=cleaned_query,
                rec=fixed_rec,
                expected_strength=expected_strength,
                expected_dosage_form=expected_dosage_form,
                include_explanation=include_explanation,
            )

    query_strengths = medicine_dataset.extract_strength_tokens(
        f"{cleaned_query} {expected_strength or ''}"
    )
    query_form = (
        medicine_dataset.extract_dosage_form(expected_dosage_form or "")
        or medicine_dataset.extract_dosage_form(cleaned_query)
    )

    owns_client = client is None
    if owns_client:
        client = medicine_sources.create_async_client()

    try:
        warnings: list[str] = []
        source_conflicts: list[SourceConflict] = []
        sources: list[SourceRecord] = []
        field_provenance: dict[str, str] = {}
        candidates: list[ProductCandidate] = []

        # 1. Explicit set_id lookup (backward-compatible)
        if set_id and set_id.strip():
            try:
                label = await medicine_sources.find_label_by_set_id(client, set_id.strip())
            except medicine_sources.SourceRequestError as exc:
                raise MedicineSourceUnavailableError(str(exc)) from exc
            if not label:
                raise MedicineNotFoundError(f"No FDA product label found for set_id '{set_id.strip()}'.")
            return await _assemble_response(
                query=cleaned_query,
                dataset_row=None,
                label=label,
                matched_via="openfda_set_id",
                query_strengths=query_strengths,
                query_form=query_form,
                candidates=[_candidate_from_openfda(label)],
                warnings=warnings,
                source_conflicts=source_conflicts,
                include_explanation=include_explanation,
            )

        # 2. Local Indian Medicine Dataset lookup
        dataset_rows = medicine_dataset.search(cleaned_query, limit=20)
        if not dataset_rows:
            stripped = medicine_dataset.strip_strength_and_form(cleaned_query)
            if stripped and stripped != medicine_dataset.norm(cleaned_query):
                dataset_rows = medicine_dataset.search(stripped, limit=20)

        dataset_row, ds_candidates, ds_warnings = _pick_dataset_match(dataset_rows, cleaned_query)
        candidates.extend(ds_candidates)
        warnings.extend(ds_warnings)

        # Ambiguous Indian dataset match -> do NOT merge or guess
        # Exception: if the query is a known generic alias (e.g. "paracetamol"),
        # proceed to generic/openFDA lookup while keeping dataset options as candidates.
        is_known_generic_alias = medicine_dataset.norm(cleaned_query) in medicine_sources.ALIASES
        if dataset_rows and dataset_row is None and not is_known_generic_alias:
            resp_dict: dict[str, Any] = {
                "success": True,
                "query": cleaned_query,
                "matched_product": None,
                "match_status": "unverified",
                "match_confidence": "low",
                "active_ingredients": [],
                "strength": query_strengths,
                "dosage_form": query_form,
                "manufacturer": None,
                "country": "India",
                "medication_type": None,
                "used_for": None,
                "safety_and_risks": {},
                "boxed_warnings": None,
                "contraindications": None,
                "side_effects": None,
                "how_typically_taken": None,
                "storage_and_handling": None,
                "emergency_info": None,
                "sources": [SourceRecord(name="Indian Medicine Dataset", matched_via="ambiguous_brand_search")],
                "source_urls": [],
                "label_date": None,
                "source_conflicts": [],
                "warnings": warnings,
                "candidates": candidates,
                "field_provenance": {},
            }
            resp_dict["missing_fields"] = _build_missing_fields(resp_dict)
            if include_explanation:
                exp, exp_warn = await generate_medicine_explanation(resp_dict)
                resp_dict["ai_explanation"] = exp
                if exp_warn:
                    resp_dict["warnings"].append(exp_warn)
            return MedicineKnowledgeResponse(**resp_dict)

        # 3. Determine ingredients & routes to search openFDA
        if dataset_row is not None:
            product_name = dataset_row["name"]
            composition = dataset_row.get("composition") or []
            raw_ingredients = [medicine_dataset.ingredient_name(c) for c in composition if medicine_dataset.ingredient_name(c)]
            routes = _routes_for_text(product_name) or _routes_for_text(query_form or "")
            warnings.append("Composition is from Indian Medicine Dataset; verify against the physical pack.")
            if dataset_row.get("discontinued"):
                warnings.append("This product is marked as discontinued in the Indian dataset.")
        else:
            raw_ingredients = [medicine_dataset.norm(medicine_dataset.strip_strength_and_form(cleaned_query) or cleaned_query)]
            routes = _routes_for_text(query_form or "") or ORAL_ROUTES
            warnings.append("Not found in Indian Medicine Dataset; searched external regulatory sources as a generic or US brand name.")

        # 4. Resolve US generic names via alias table + RxNorm
        us_names = [await medicine_sources.us_name(client, ing) for ing in raw_ingredients]
        us_names = [u for u in us_names if u]

        # 5. Query openFDA (graceful on external failure if Indian dataset matched)
        label: dict[str, Any] | None = None
        matched_via = ""
        openfda_error: str | None = None
        openfda_candidates: list[dict[str, Any]] = []

        try:
            if dataset_row is None:
                # Try exact US brand match first when searching a non-Indian name
                brand_labels = await medicine_sources.find_labels_by_brand(client, cleaned_query, routes)
                if brand_labels:
                    openfda_candidates = brand_labels
                    label = brand_labels[0]
                    matched_via = "openfda_brand_match"

            if label is None and us_names:
                ing_labels = await medicine_sources.find_labels_by_ingredients(client, us_names, routes)
                if ing_labels:
                    openfda_candidates = ing_labels
                    label = ing_labels[0]
                    matched_via = "openfda_ingredient_match"
        except medicine_sources.SourceRequestError as exc:
            openfda_error = str(exc)
            logger.warning("openFDA unavailable during lookup for '%s': %s", cleaned_query, exc)

        if label is None and dataset_row is None:
            if openfda_error:
                raise MedicineSourceUnavailableError(
                    f"External medicine sources are unavailable ({openfda_error})."
                )
            raise MedicineNotFoundError(f"No matching medicine records found for '{cleaned_query}'.")

        if openfda_error and dataset_row is not None:
            warnings.append("openFDA service was unavailable; returning Indian dataset composition only.")

        for c_lbl in openfda_candidates[:5]:
            cand = _candidate_from_openfda(c_lbl)
            if cand.set_id and not any(existing.set_id == cand.set_id for existing in candidates):
                candidates.append(cand)

        return await _assemble_response(
            query=cleaned_query,
            dataset_row=dataset_row,
            label=label,
            matched_via=matched_via,
            query_strengths=query_strengths,
            query_form=query_form,
            candidates=candidates,
            warnings=warnings,
            source_conflicts=source_conflicts,
            include_explanation=include_explanation,
        )
    finally:
        if owns_client and client is not None:
            await client.aclose()


async def _assemble_response(
    query: str,
    dataset_row: dict[str, Any] | None,
    label: dict[str, Any] | None,
    matched_via: str,
    query_strengths: list[str],
    query_form: str | None,
    candidates: list[ProductCandidate],
    warnings: list[str],
    source_conflicts: list[SourceConflict],
    include_explanation: bool,
) -> MedicineKnowledgeResponse:
    """Assemble standardized response while strictly enforcing product identity & provenance."""
    sources: list[SourceRecord] = []
    source_urls: list[str] = []
    field_provenance: dict[str, str] = {}

    openfda = (label or {}).get("openfda", {}) or {}
    fda_brands = _clean_openfda_list(openfda, "brand_name")
    fda_generics = _clean_openfda_list(openfda, "generic_name")
    fda_substances = _clean_openfda_list(openfda, "substance_name")
    fda_manufacturers = _clean_openfda_list(openfda, "manufacturer_name")
    fda_routes = _clean_openfda_list(openfda, "route")
    fda_product_types = _clean_openfda_list(openfda, "product_type")
    fda_strength_text = " ".join(_clean_list_field(label or {}, "dosage_forms_and_strengths", "active_ingredient"))
    fda_strengths = medicine_dataset.extract_strength_tokens(fda_strength_text)

    set_id = str((label or {}).get("set_id") or "") or None
    label_date = str((label or {}).get("effective_time") or "") or None

    # Determine product identity and match_status
    if dataset_row is not None:
        matched_product = dataset_row["name"]
        manufacturer = dataset_row.get("manufacturer") or None
        country = dataset_row.get("country") or "India"
        composition = dataset_row.get("composition") or []
        product_strengths = medicine_dataset.extract_strength_tokens(" ".join(composition) + " " + matched_product)
        dosage_form = medicine_dataset.extract_dosage_form(matched_product) or query_form
        active_ingredients = composition or fda_substances

        sources.append(SourceRecord(
            name="Indian Medicine Dataset",
            matched_via="brand_match",
            fields_provided=["matched_product", "active_ingredients", "strength", "dosage_form", "manufacturer"],
        ))
        field_provenance["matched_product"] = "Indian Medicine Dataset"
        field_provenance["active_ingredients"] = "Indian Medicine Dataset"
        field_provenance["strength"] = "Indian Medicine Dataset"

        if label:
            # Check if US FDA brand matches Indian brand (never silently equate e.g. Urimax D with JALYN)
            ds_base = medicine_dataset.norm(medicine_dataset.strip_strength_and_form(matched_product))
            fda_brand_norms = [medicine_dataset.norm(b) for b in fda_brands]
            fda_generic_norms = [medicine_dataset.norm(g) for g in fda_generics]
            brand_matches_fda = any(ds_base == fb or ds_base in fb for fb in fda_brand_norms)
            generic_matches_query = any(medicine_dataset.norm(query) == fg for fg in fda_generic_norms)

            if brand_matches_fda or generic_matches_query:
                match_status = "verified"
                match_confidence = "high"
            else:
                match_status = "possible"
                match_confidence = "medium"
                fda_label_name = fda_brands[0] if fda_brands else (fda_generics[0] if fda_generics else "US FDA product")
                conflict_msg = (
                    f"US FDA label found is for '{fda_label_name}' (ingredient-matched reference), "
                    f"not Indian brand '{matched_product}'. Verify exact brand, strength, and formulation before use."
                )
                warnings.append(conflict_msg)
                source_conflicts.append(SourceConflict(
                    field="matched_product",
                    details=conflict_msg,
                    values_by_source={
                        "Indian Medicine Dataset": f"{matched_product} ({manufacturer or 'Unknown manufacturer'}, India)",
                        "openFDA": f"{fda_label_name} ({fda_manufacturers[0] if fda_manufacturers else 'Unknown manufacturer'}, US)",
                    },
                ))
        else:
            match_status = "unverified"
            match_confidence = "low"
            warnings.append(
                "No matching US FDA drug label found; clinical usage, warnings, side effects, and overdose details are unavailable."
            )
    else:
        # Found directly in openFDA (generic or US brand)
        matched_product = fda_brands[0] if fda_brands else (fda_generics[0] if fda_generics else None)
        manufacturer = fda_manufacturers[0] if fda_manufacturers else None
        country = "US"
        product_strengths = fda_strengths
        dosage_form = (fda_routes[0] if fda_routes else None) or query_form
        active_ingredients = fda_substances or fda_generics

        q_norm = medicine_dataset.norm(medicine_dataset.strip_strength_and_form(query) or query)
        brand_or_generic_exact = any(
            q_norm == medicine_dataset.norm(x)
            for x in (fda_brands + fda_generics + fda_substances)
        )
        if brand_or_generic_exact:
            match_status = "verified"
            match_confidence = "high"
        else:
            match_status = "possible"
            match_confidence = "medium"
            warnings.append(
                f"Matched openFDA product '{matched_product}' via ingredient/partial match for '{query}'. Confirm exact product identity."
            )

    # Check strength & dosage form consistency
    sf_warnings, sf_conflicts = _check_strength_and_form(
        expected_strengths=query_strengths,
        expected_form=query_form,
        label_strengths=fda_strengths,
        label_routes=fda_routes,
        label_text_for_form=fda_strength_text,
        product_strengths=product_strengths,
    )
    if sf_warnings:
        warnings.extend(sf_warnings)
        source_conflicts.extend(sf_conflicts)
        if match_status == "verified":
            match_status = "possible"
            match_confidence = "medium"

    # Extract clinical sections from openFDA label if present
    used_for = _join_field(label or {}, "indications_and_usage", "purpose")
    boxed_warnings = _join_field(label or {}, "boxed_warning")
    warnings_text = _join_field(label or {}, "warnings", "warnings_and_cautions", "do_not_use", "stop_use")
    contraindications = _join_field(label or {}, "contraindications")
    side_effects = _join_field(label or {}, "adverse_reactions")
    drug_interactions = _join_field(label or {}, "drug_interactions")
    precautions = _join_field(label or {}, "general_precautions", "precautions")
    pregnancy = _join_field(label or {}, "pregnancy", "pregnancy_or_breast_feeding")
    how_typically_taken = _join_field(label or {}, "dosage_and_administration")
    storage_and_handling = _join_field(label or {}, "storage_and_handling", "how_supplied")
    emergency_info = _extract_emergency_info(label or {})
    medication_type = f"{fda_product_types[0]} (US status)" if fda_product_types else None

    if label:
        dailymed_url = (
            f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"
            if set_id
            else None
        )
        openfda_url = f"{OPENFDA_URL}?search=set_id:{set_id}" if set_id else OPENFDA_URL
        if dailymed_url:
            source_urls.append(dailymed_url)
        source_urls.append(openfda_url)

        fda_fields = [
            name for name, val in [
                ("used_for", used_for),
                ("boxed_warnings", boxed_warnings),
                ("contraindications", contraindications),
                ("side_effects", side_effects),
                ("how_typically_taken", how_typically_taken),
                ("storage_and_handling", storage_and_handling),
                ("emergency_info", emergency_info),
            ]
            if val is not None
        ]
        for fname in fda_fields:
            field_provenance[fname] = "openFDA / DailyMed"

        sources.append(SourceRecord(
            name="openFDA / DailyMed",
            url=dailymed_url or openfda_url,
            label_date=label_date,
            set_id=set_id,
            matched_via=matched_via or "openfda",
            fields_provided=fda_fields,
        ))

    safety_and_risks: dict[str, Any] = {
        "boxed_warnings": boxed_warnings or NA,
        "warnings": warnings_text or NA,
        "contraindications": contraindications or NA,
        "side_effects": side_effects or NA,
        "drug_interactions": drug_interactions or NA,
        "precautions": precautions or NA,
        "pregnancy": pregnancy or NA,
    }

    resp_dict: dict[str, Any] = {
        "success": True,
        "query": query,
        "matched_product": matched_product,
        "match_status": match_status,
        "match_confidence": match_confidence,
        "active_ingredients": active_ingredients,
        "strength": product_strengths or fda_strengths or query_strengths,
        "dosage_form": dosage_form,
        "manufacturer": manufacturer,
        "country": country,
        "medication_type": medication_type,
        "used_for": used_for,
        "safety_and_risks": safety_and_risks,
        "boxed_warnings": boxed_warnings,
        "contraindications": contraindications,
        "side_effects": side_effects,
        "how_typically_taken": how_typically_taken,
        "storage_and_handling": storage_and_handling,
        "emergency_info": emergency_info,
        "sources": sources,
        "source_urls": source_urls,
        "label_date": label_date,
        "source_conflicts": source_conflicts,
        "warnings": list(dict.fromkeys(warnings)),
        "candidates": candidates,
        "field_provenance": field_provenance,
    }
    resp_dict["missing_fields"] = _build_missing_fields(resp_dict)

    if include_explanation:
        explanation, exp_warning = await generate_medicine_explanation(resp_dict)
        resp_dict["ai_explanation"] = explanation
        if exp_warning:
            resp_dict["warnings"].append(exp_warning)

    return MedicineKnowledgeResponse(**resp_dict)


async def _assemble_fixed_csv_response(
    query: str,
    rec: dict[str, Any],
    expected_strength: str | None,
    expected_dosage_form: str | None,
    include_explanation: bool,
) -> MedicineKnowledgeResponse:
    """Build standardized MedicineKnowledgeResponse directly from `data/medicine_database.csv`."""
    ver_status = rec.get("verification_status") or "needs_verification"
    if ver_status == "verified":
        match_status = "verified"
        match_confidence = "high"
    elif ver_status == "partially_verified":
        match_status = "possible"
        match_confidence = "medium"
    else:
        match_status = "unverified"
        match_confidence = "low"

    warnings: list[str] = []
    if ver_status != "verified":
        warnings.append(
            f"Record '{rec['medicine_name']}' is marked '{ver_status}' in the local medicine database."
        )

    active_ingredients = rec.get("active_ingredients_list") or (
        [rec["active_ingredient"]] if rec.get("active_ingredient") else []
    )
    strength_list = [rec["strength"]] if rec.get("strength") else []
    source_urls = rec.get("source_urls_list") or (
        [rec["source_url"]] if rec.get("source_url") else []
    )
    source_name = rec.get("source_name") or "Local Medicine Database (CSV)"
    provided_fields = [
        k for k in (
            "medicine_name",
            "active_ingredient",
            "strength",
            "dosage_form",
            "typical_dosage",
            "usage",
            "how_typically_taken",
            "common_side_effects",
            "overdose_information",
            "storage_and_handling",
            "emergency_info",
            "safety_warnings",
        )
        if rec.get(k)
    ]
    if source_urls:
        sources = [
            SourceRecord(
                name=source_name,
                url=url,
                matched_via="fixed_csv",
                fields_provided=provided_fields,
            )
            for url in source_urls
        ]
    else:
        sources = [
            SourceRecord(
                name=source_name,
                url=None,
                matched_via="fixed_csv",
                fields_provided=provided_fields,
            )
        ]

    if expected_strength and strength_list and rec["strength"].lower() != "needs_verification":
        if expected_strength.lower().replace(" ", "") not in rec["strength"].lower().replace(" ", ""):
            warnings.append(
                f"Prescribed strength '{expected_strength}' differs from database strength '{rec['strength']}'."
            )
    if expected_dosage_form and rec.get("dosage_form"):
        if expected_dosage_form.lower() != rec["dosage_form"].lower():
            warnings.append(
                f"Prescribed dosage form '{expected_dosage_form}' differs from database form '{rec['dosage_form']}'."
            )

    emergency_combined = rec.get("emergency_info")
    overdose_info = rec.get("overdose_information")

    resp_dict: dict[str, Any] = {
        "success": True,
        "medicine_id": rec["medicine_id"],
        "query": query,
        "matched_product": rec["medicine_name"],
        "match_status": match_status,
        "match_confidence": match_confidence,
        "verification_status": ver_status,
        "active_ingredients": active_ingredients,
        "strength": strength_list,
        "dosage_form": rec.get("dosage_form"),
        "typical_dosage": rec.get("typical_dosage"),
        "overdose_information": overdose_info,
        "manufacturer": rec.get("manufacturer"),
        "country": None,
        "medication_type": rec.get("dosage_form"),
        "used_for": rec.get("usage"),
        "safety_and_risks": {
            "warnings": rec.get("safety_warnings") or NA,
            "side_effects": rec.get("common_side_effects") or NA,
            "overdose_information": overdose_info or NA,
        },
        "boxed_warnings": None,
        "contraindications": None,
        "side_effects": rec.get("common_side_effects"),
        "how_typically_taken": rec.get("how_typically_taken"),
        "storage_and_handling": rec.get("storage_and_handling"),
        "emergency_info": emergency_combined,
        "sources": sources,
        "source_urls": source_urls,
        "label_date": None,
        "source_conflicts": [],
        "warnings": warnings,
        "candidates": [],
        "field_provenance": {
            "source_type": "fixed_csv",
            "matched_product": source_name,
        },
        "ai_explanation": None,
    }
    resp_dict["missing_fields"] = _build_missing_fields(resp_dict)
    return MedicineKnowledgeResponse(**resp_dict)
