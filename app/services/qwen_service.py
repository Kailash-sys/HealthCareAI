"""
External Qwen2.5-VL-3B-Instruct Prescription Reader integration service.
Communicates with the Colab/cloud FastAPI inference server via QWEN_API_URL
without loading any model weights locally.
"""

from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)


class QwenServiceError(Exception):
    """Base error for Qwen API integration."""


class QwenUnavailableError(QwenServiceError):
    """Raised when Qwen API URL is missing or the Colab/ngrok server is unreachable."""


class QwenTimeoutError(QwenServiceError):
    """Raised when Qwen inference times out."""


class QwenInvalidResponseError(QwenServiceError):
    """Raised when Qwen returns invalid JSON or unexpected schema."""


def _get_qwen_predict_url() -> str:
    url = (os.getenv("QWEN_API_URL") or "").strip()
    if not url:
        raise QwenUnavailableError("Prescription AI service is not configured.")
    return url


def _get_qwen_base_url() -> str:
    predict_url = _get_qwen_predict_url()
    parsed = urlparse(predict_url)
    path = parsed.path.rstrip("/")
    if path.endswith("/predict"):
        path = path[: -len("/predict")]
    return f"{parsed.scheme}://{parsed.netloc}{path}".rstrip("/")


def _get_timeout() -> float:
    try:
        return float(os.getenv("QWEN_API_TIMEOUT", "60"))
    except ValueError:
        return 60.0


def _normalize_field(value: Any, preserve_unclear: bool = True) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        return "UNCLEAR" if preserve_unclear else ""
    return text


def _normalize_qwen_payload(raw: dict[str, Any], fallback_filename: str) -> dict[str, Any]:
    """Validate and normalize Qwen /predict JSON without inventing missing details."""
    if not isinstance(raw, dict):
        raise QwenInvalidResponseError("Invalid response format from prescription AI service.")

    if raw.get("success") is False:
        raise QwenInvalidResponseError("Prescription AI service could not process the image.")

    prescription_data = raw.get("prescription_data")
    if not isinstance(prescription_data, dict):
        raise QwenInvalidResponseError("Missing prescription_data in AI service response.")

    raw_medicines = prescription_data.get("medicines")
    if not isinstance(raw_medicines, list):
        raw_medicines = []

    normalized_medicines: list[dict[str, Any]] = []
    for item in raw_medicines:
        if not isinstance(item, dict):
            continue
        med_name = _normalize_field(item.get("medicine_name"), preserve_unclear=True)
        dosage = _normalize_field(item.get("dosage"), preserve_unclear=True)
        frequency = _normalize_field(item.get("frequency"), preserve_unclear=True)
        duration = _normalize_field(item.get("duration"), preserve_unclear=True)
        instructions = _normalize_field(item.get("instructions"), preserve_unclear=True)

        is_unclear = any(
            "UNCLEAR" in val.upper()
            for val in (med_name, dosage, frequency, duration, instructions)
        )

        normalized_medicines.append({
            "medicine_name": med_name,
            "dosage": dosage,
            "frequency": frequency,
            "duration": duration,
            "instructions": instructions,
            "is_unclear": is_unclear,
        })

    other_instructions_raw = prescription_data.get("other_instructions")
    other_instructions = (
        [str(x).strip() for x in other_instructions_raw if str(x).strip()]
        if isinstance(other_instructions_raw, list)
        else []
    )

    return {
        "success": True,
        "filename": str(raw.get("filename") or fallback_filename),
        "extracted_text": str(raw.get("extracted_text") or "").strip(),
        "patient_name": str(prescription_data.get("patient_name") or "").strip(),
        "doctor_name": str(prescription_data.get("doctor_name") or "").strip(),
        "medicines": normalized_medicines,
        "other_instructions": other_instructions,
    }


def check_qwen_health() -> dict[str, Any]:
    """Check external Qwen API /health status without exposing internal URLs."""
    base_url = _get_qwen_base_url()
    headers = {"ngrok-skip-browser-warning": "true"}

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(f"{base_url}/health", headers=headers)
            if resp.status_code == 404:
                resp = client.get(f"{base_url}/", headers=headers)
    except httpx.TimeoutException:
        raise QwenTimeoutError("Prescription AI health check timed out.")
    except httpx.HTTPError:
        raise QwenUnavailableError("Prescription AI server is currently unreachable.")

    if resp.status_code != 200:
        raise QwenUnavailableError("Prescription AI server returned an unavailable status.")

    try:
        data = resp.json()
    except ValueError:
        data = {"status": "ok"}

    return {
        "available": True,
        "details": data if isinstance(data, dict) else {"status": "ok"},
    }


def extract_prescription_with_qwen(
    image_bytes: bytes,
    filename: str,
    content_type: str = "image/jpeg",
) -> dict[str, Any]:
    """
    Forward a prescription image to the external Qwen2.5-VL-3B /predict endpoint
    using multipart/form-data field name 'file'.
    """
    predict_url = _get_qwen_predict_url()
    timeout = _get_timeout()
    headers = {"ngrok-skip-browser-warning": "true"}
    files = {"file": (filename, image_bytes, content_type)}

    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(predict_url, files=files, headers=headers)
    except httpx.TimeoutException:
        logger.warning("Qwen API inference timed out after %.1fs", timeout)
        raise QwenTimeoutError("Prescription AI inference timed out. Please try again.")
    except httpx.HTTPError as exc:
        logger.warning("Qwen API connection error: %s", type(exc).__name__)
        raise QwenUnavailableError("Prescription AI server is currently unavailable.")

    if resp.status_code in (502, 503, 504, 404):
        logger.warning("Qwen API returned HTTP %s", resp.status_code)
        raise QwenUnavailableError("Prescription AI server is currently offline or restarting.")

    if resp.status_code != 200:
        logger.warning("Qwen API returned unexpected HTTP %s", resp.status_code)
        raise QwenInvalidResponseError("Prescription AI service failed to process the image.")

    try:
        raw_json = resp.json()
    except ValueError:
        logger.warning("Qwen API returned non-JSON response")
        raise QwenInvalidResponseError("Prescription AI service returned an invalid response.")

    return _normalize_qwen_payload(raw_json, fallback_filename=filename)
