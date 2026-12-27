"""Groq LLM service for generating simple medicine explanations and health assistant chat."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

from app.core.config import GROQ_API_KEY, GROQ_MODEL, GROQ_TIMEOUT
from app.schemas.medicine_knowledge import MedicineAIExplanation
from app.services.prompts import (
    MEDICINE_EXPLANATION_SYSTEM_PROMPT,
    build_medicine_explanation_prompt,
)

logger = logging.getLogger(__name__)


def _extract_json_object(raw_text: str) -> str:
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text or "", flags=re.DOTALL).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    return match.group(0) if match else cleaned


def _strip_think_tags(raw_text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", raw_text or "", flags=re.DOTALL).strip()


def _create_completion_kwargs(
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if GROQ_MODEL.startswith("openai/gpt-oss"):
        kwargs["reasoning_effort"] = "low"
    return kwargs


def _format_groq_error(exc: Exception, context: str) -> str:
    """Log safe diagnostic details and return a user-safe message without exposing secrets."""
    status_code = getattr(exc, "status_code", None)
    err_name = type(exc).__name__
    logger.warning(
        "Groq %s failed: error=%s status=%s model=%s",
        context,
        err_name,
        status_code,
        GROQ_MODEL,
    )
    if err_name == "AuthenticationError" or status_code == 401:
        return "AI service authentication failed. Please check the backend GROQ_API_KEY configuration."
    if err_name == "NotFoundError" or status_code == 404:
        return f"Configured Groq model '{GROQ_MODEL}' was not found or is not enabled for this API key."
    if err_name == "RateLimitError" or status_code == 429:
        return "AI service is currently busy (rate limit reached). Please wait a moment and try again."
    if err_name in ("APITimeoutError", "APIConnectionError"):
        return "AI service timed out or could not be reached. Please try again."
    if status_code and int(status_code) >= 500:
        return "AI service is experiencing a temporary server error. Please try again shortly."
    return f"AI service is temporarily unavailable ({err_name})."


def _call_groq_sync(
    medicine_info: dict[str, Any],
    prescribed_context: dict[str, Any] | None = None,
) -> tuple[MedicineAIExplanation | None, str | None]:
    """
    Synchronous Groq call with strict JSON parsing and graceful fallback.
    Returns (MedicineAIExplanation, None) on success or (None, warning_message) on failure.
    """
    if not GROQ_API_KEY:
        return None, "Groq API key is not configured; returning raw medicine data without AI explanation."

    try:
        from groq import Groq

        client = Groq(api_key=GROQ_API_KEY, timeout=GROQ_TIMEOUT)
        user_prompt = build_medicine_explanation_prompt(
            medicine_info=medicine_info,
            prescribed_context=prescribed_context,
        )

        response = client.chat.completions.create(
            **_create_completion_kwargs(
                messages=[
                    {"role": "system", "content": MEDICINE_EXPLANATION_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=1800,
            )
        )

        raw_content = (response.choices[0].message.content or "").strip()
        if not raw_content:
            return None, "Groq returned an empty explanation; returning raw medicine data."

        json_str = _extract_json_object(raw_content)
        parsed = json.loads(json_str)

        if not parsed.get("source_references"):
            parsed["source_references"] = list(medicine_info.get("source_urls") or [])

        explanation = MedicineAIExplanation.model_validate(parsed)
        return explanation, None

    except json.JSONDecodeError:
        logger.warning("Groq returned invalid JSON for medicine explanation (model=%s)", GROQ_MODEL)
        return None, "AI explanation could not be parsed as valid JSON; returning raw medicine data."
    except Exception as exc:
        return None, _format_groq_error(exc, "medicine explanation")


async def generate_medicine_explanation(
    medicine_info: dict[str, Any],
    prescribed_context: dict[str, Any] | None = None,
) -> tuple[MedicineAIExplanation | None, str | None]:
    """Async wrapper around Groq medicine explanation generation."""
    return await asyncio.to_thread(_call_groq_sync, medicine_info, prescribed_context)


def _chat_completion_sync(
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 1600,
) -> tuple[str | None, str | None]:
    """
    Reusable synchronous Groq chat completion helper.
    Returns (assistant_text, None) on success or (None, warning_message) on failure.
    """
    if not GROQ_API_KEY:
        return None, "Groq API key is not configured."

    try:
        from groq import Groq

        client = Groq(api_key=GROQ_API_KEY, timeout=GROQ_TIMEOUT)
        response = client.chat.completions.create(
            **_create_completion_kwargs(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        )
        content = _strip_think_tags(response.choices[0].message.content or "")
        if not content:
            logger.warning("Groq returned empty chat content (model=%s)", GROQ_MODEL)
            return None, "AI service returned an empty response. Please try again."
        return content, None
    except Exception as exc:
        return None, _format_groq_error(exc, "chat completion")


async def chat_completion_async(
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 1600,
) -> tuple[str | None, str | None]:
    """Async wrapper around reusable Groq chat completion."""
    return await asyncio.to_thread(_chat_completion_sync, messages, temperature, max_tokens)
