"""
AI Health Assistant orchestration service.

Connects:
- Authenticated patient's saved prescriptions (Supabase RLS isolated)
- Medicine Knowledge Service (Indian dataset + RxNorm + openFDA)
- Reusable Groq LLM chat completion (`groq_service.chat_completion_async`)
- Multilingual responses (English, Hindi, Gujarati) and strict medical safety guardrails
"""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any

from app.core.security import AuthenticatedUser
from app.database.connection import get_supabase
from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantPrescriptionSummary,
    AssistantSourceRef,
)
from app.services import medicine_dataset, medicine_sources
from app.services.groq_service import chat_completion_async
from app.services.medicine_knowledge_service import (
    MedicineNotFoundError,
    MedicineSourceUnavailableError,
    get_medicine_information_async,
)
from app.services.prompts import (
    HEALTH_ASSISTANT_SYSTEM_PROMPT,
    LANGUAGE_NAMES,
    build_assistant_context_message,
)

logger = logging.getLogger(__name__)

PRESCRIPTIONS_TABLE = "prescriptions"

EMERGENCY_KEYWORDS = (
    "chest pain",
    "shortness of breath",
    "difficulty breathing",
    "can't breathe",
    "cannot breathe",
    "unconscious",
    "fainting",
    "overdose",
    "took too many",
    "swelling of face",
    "anaphylaxis",
    "severe bleeding",
    "seizure",
    "suicidal",
)

PRESCRIPTION_INTENT_KEYWORDS = (
    "prescription",
    "my medicine",
    "my medicines",
    "prescribed",
    "doctor wrote",
    "latest",
    "पर्ची",
    "દવા",
    "પ્રિસ્ક્રિપ્શન",
)

STOPWORDS = {
    "what", "is", "are", "the", "for", "used", "use", "about", "tell", "me", "my",
    "this", "that", "medicine", "medicines", "drug", "tablet", "capsule", "syrup",
    "side", "effects", "effect", "precautions", "warning", "warnings", "explain",
    "how", "take", "taken", "should", "can", "could", "would", "with", "and", "or",
    "latest", "prescription", "doctor", "instructions", "dose", "dosage", "storage",
    "store", "overdose", "emergency", "please", "in", "hindi", "gujarati", "english",
}


class PrescriptionAccessError(Exception):
    """Raised when a requested prescription_id does not exist or belongs to another user."""


def _detect_emergency(message: str) -> str | None:
    lowered = (message or "").lower()
    if any(kw in lowered for kw in EMERGENCY_KEYWORDS):
        return (
            "If you or someone else is experiencing severe or emergency symptoms (such as chest pain, "
            "trouble breathing, severe allergic swelling, fainting, or suspected overdose), please seek "
            "immediate emergency medical care or call local emergency services right away."
        )
    return None


def _fetch_user_prescriptions(
    user: AuthenticatedUser,
    prescription_id: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Fetch only the authenticated user's prescriptions via Supabase RLS."""
    try:
        supabase = get_supabase(access_token=user.access_token)
        result = (
            supabase.table(PRESCRIPTIONS_TABLE)
            .select("*")
            .eq("user_id", user.id)
            .order("created_at", desc=True)
            .limit(10)
            .execute()
        )
        rows = result.data or []
    except Exception as exc:
        logger.warning("Unable to load prescriptions for assistant (%s)", type(exc).__name__)
        if prescription_id:
            raise PrescriptionAccessError("Unable to retrieve the requested prescription.") from exc
        return [], None

    if prescription_id:
        matched = next((r for r in rows if str(r.get("id")) == prescription_id), None)
        if not matched:
            raise PrescriptionAccessError(
                "Requested prescription was not found in your account."
            )
        return rows, matched

    return rows, (rows[0] if rows else None)


def _extract_candidate_medicine_queries(
    message: str,
    selected_prescription: dict[str, Any] | None,
) -> list[str]:
    """Identify medicine names mentioned in the user message or in their selected prescription."""
    queries: list[str] = []
    msg_lower = (message or "").lower()

    # 1. Check medicines already present in the selected prescription
    if selected_prescription:
        for med in selected_prescription.get("medicines") or []:
            name = str(med.get("medicine_name") or "").strip()
            if not name or "UNCLEAR" in name.upper():
                continue
            if name.lower() in msg_lower or any(
                tok in msg_lower for tok in name.lower().split() if len(tok) >= 4
            ):
                if name not in queries:
                    queries.append(name)

        # If user asks generally about their prescription, include up to 3 non-unclear meds
        if not queries and any(kw in msg_lower for kw in PRESCRIPTION_INTENT_KEYWORDS):
            for med in selected_prescription.get("medicines") or []:
                name = str(med.get("medicine_name") or "").strip()
                if name and "UNCLEAR" not in name.upper() and name not in queries:
                    queries.append(name)
                if len(queries) >= 3:
                    break

    # 2. Check explicit medicine names in the user's message against Indian dataset or known aliases
    if not queries:
        tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", message or "")
        filtered = [t for t in tokens if len(t) >= 3 and t.lower() not in STOPWORDS]
        # Try 2-word phrases first (e.g., "Dolo 650", "Urimax D"), then single tokens
        candidates: list[str] = []
        for i in range(len(filtered) - 1):
            candidates.append(f"{filtered[i]} {filtered[i + 1]}")
        candidates.extend(filtered)

        for cand in candidates:
            c_norm = medicine_dataset.norm(cand)
            if c_norm in medicine_sources.ALIASES or medicine_dataset.search(cand, limit=1):
                if cand not in queries:
                    queries.append(cand)
                if len(queries) >= 2:
                    break

    return queries[:3]


def _format_prescription_for_prompt(rx: dict[str, Any]) -> dict[str, Any]:
    """Keep Section A (doctor's prescribed instructions) clean and separate from reference labels."""
    clean_meds: list[dict[str, Any]] = []
    for med in rx.get("medicines") or []:
        clean_meds.append({
            "medicine_name_as_written": med.get("medicine_name"),
            "prescribed_dosage": med.get("dosage"),
            "prescribed_frequency": med.get("frequency"),
            "prescribed_duration": med.get("duration"),
            "prescribed_instructions": med.get("instructions"),
            "is_unclear": bool(med.get("is_unclear", False)),
            "verification_warnings": med.get("verification_warnings") or [],
        })
    return {
        "prescription_id": rx.get("id"),
        "filename": rx.get("filename"),
        "doctor_name": rx.get("doctor_name"),
        "created_at": rx.get("created_at"),
        "medicines": clean_meds,
        "other_instructions": rx.get("other_instructions") or [],
    }


async def run_assistant_chat(
    payload: AssistantChatRequest,
    current_user: AuthenticatedUser,
) -> AssistantChatResponse:
    """Process an authenticated multilingual AI Health Assistant turn."""
    conversation_id = payload.conversation_id or str(uuid.uuid4())
    emergency_warning = _detect_emergency(payload.message)

    all_prescriptions, selected_rx = _fetch_user_prescriptions(
        user=current_user,
        prescription_id=payload.prescription_id,
    )

    available_summaries = [
        AssistantPrescriptionSummary(
            id=str(rx.get("id") or ""),
            filename=str(rx.get("filename") or ""),
            doctor_name=str(rx.get("doctor_name") or ""),
            created_at=rx.get("created_at"),
            medicine_names=[
                str(m.get("medicine_name") or "")
                for m in (rx.get("medicines") or [])
                if m.get("medicine_name")
            ],
        )
        for rx in all_prescriptions
    ]

    relevant_sources: list[AssistantSourceRef] = []
    prescription_prompt_data: dict[str, Any] | None = None
    medicine_contexts: list[dict[str, Any]] = []

    if selected_rx is not None:
        prescription_prompt_data = _format_prescription_for_prompt(selected_rx)
        relevant_sources.append(AssistantSourceRef(
            type="prescription",
            title=f"Saved Prescription ({selected_rx.get('doctor_name') or selected_rx.get('filename') or 'Record'})",
            detail=f"ID: {selected_rx.get('id')}",
        ))

    med_queries = _extract_candidate_medicine_queries(payload.message, selected_rx)
    if med_queries:
        async with medicine_sources.create_async_client() as client:
            for med_name in med_queries:
                try:
                    info = await get_medicine_information_async(
                        medicine_name=med_name,
                        include_explanation=False,
                        client=client,
                    )
                    info_dict = info.model_dump(exclude={"ai_explanation"})
                    medicine_contexts.append(info_dict)
                    first_url = info.source_urls[0] if info.source_urls else None
                    relevant_sources.append(AssistantSourceRef(
                        type="medicine_knowledge",
                        title=info.matched_product or med_name,
                        detail=f"Match status: {info.match_status}",
                        url=first_url,
                    ))
                except (MedicineNotFoundError, MedicineSourceUnavailableError):
                    continue
                except Exception as exc:
                    logger.warning("Assistant medicine lookup failed for '%s': %s", med_name, type(exc).__name__)

    system_prompt = HEALTH_ASSISTANT_SYSTEM_PROMPT.format(
        target_language=LANGUAGE_NAMES.get(payload.language, "English")
    )
    context_msg = build_assistant_context_message(
        language=payload.language,
        prescription_context=prescription_prompt_data,
        medicine_contexts=medicine_contexts,
        total_prescriptions=len(all_prescriptions),
    )

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        {"role": "system", "content": context_msg},
    ]
    for turn in payload.history[-10:]:
        messages.append({"role": turn.role, "content": turn.content})
    messages.append({"role": "user", "content": payload.message})

    assistant_text, groq_warning = await chat_completion_async(messages=messages)

    safety_warning = emergency_warning
    if assistant_text is None:
        # Graceful fallback when Groq is unavailable
        fallback_parts = [
            "I am temporarily unable to generate a full AI response because the language model service is unavailable."
        ]
        if selected_rx:
            med_names = [
                str(m.get("medicine_name") or "")
                for m in (selected_rx.get("medicines") or [])
                if m.get("medicine_name")
            ]
            if med_names:
                fallback_parts.append(
                    f"From your saved prescription ({selected_rx.get('filename', 'latest')}), "
                    f"the listed medicines are: {', '.join(med_names)}."
                )
        fallback_parts.append(
            "Please consult your doctor or pharmacist for medical advice."
        )
        assistant_text = " ".join(fallback_parts)
        safety_warning = groq_warning or safety_warning

    return AssistantChatResponse(
        success=True,
        user_message=payload.message,
        assistant_response=assistant_text,
        language=payload.language,
        conversation_id=conversation_id,
        relevant_sources=relevant_sources,
        safety_warning=safety_warning,
        prescriptions_checked=len(all_prescriptions),
        available_prescriptions=available_summaries,
    )
