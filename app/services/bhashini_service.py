"""
BHASHINI Speech (ASR/TTS) and Translation (NMT) integration service.

Uses backend environment variables only so credentials are never exposed to the browser.
Service IDs and inference URL must be configured via environment variables; no fake IDs are hardcoded.
"""

from __future__ import annotations

import base64
import logging
from typing import Any

import httpx

from app.core.config import (
    BHASHINI_API_KEY,
    BHASHINI_ASR_SERVICE_ID_EN,
    BHASHINI_ASR_SERVICE_ID_GU,
    BHASHINI_ASR_SERVICE_ID_HI,
    BHASHINI_AUTHORIZATION_TOKEN,
    BHASHINI_INFERENCE_URL,
    BHASHINI_NMT_SERVICE_ID_EN_GU,
    BHASHINI_NMT_SERVICE_ID_EN_HI,
    BHASHINI_NMT_SERVICE_ID_GU_EN,
    BHASHINI_NMT_SERVICE_ID_HI_EN,
    BHASHINI_TIMEOUT,
    BHASHINI_TTS_SERVICE_ID_EN,
    BHASHINI_TTS_SERVICE_ID_GU,
    BHASHINI_TTS_SERVICE_ID_HI,
    BHASHINI_USER_ID,
)

logger = logging.getLogger(__name__)

ASR_SERVICE_IDS = {
    "en": BHASHINI_ASR_SERVICE_ID_EN,
    "hi": BHASHINI_ASR_SERVICE_ID_HI,
    "gu": BHASHINI_ASR_SERVICE_ID_GU,
}

TTS_SERVICE_IDS = {
    "en": BHASHINI_TTS_SERVICE_ID_EN,
    "hi": BHASHINI_TTS_SERVICE_ID_HI,
    "gu": BHASHINI_TTS_SERVICE_ID_GU,
}

NMT_SERVICE_IDS = {
    ("en", "hi"): BHASHINI_NMT_SERVICE_ID_EN_HI,
    ("en", "gu"): BHASHINI_NMT_SERVICE_ID_EN_GU,
    ("hi", "en"): BHASHINI_NMT_SERVICE_ID_HI_EN,
    ("gu", "en"): BHASHINI_NMT_SERVICE_ID_GU_EN,
}


class BhashiniConfigError(Exception):
    """Raised when BHASHINI credentials, inference URL, or service IDs are missing."""


class BhashiniRequestError(Exception):
    """Raised when BHASHINI inference API fails or returns an invalid payload."""


def get_voice_status() -> dict[str, Any]:
    """Report BHASHINI configuration readiness without exposing secret values."""
    missing: list[str] = []
    if not BHASHINI_INFERENCE_URL:
        missing.append("BHASHINI_INFERENCE_URL")
    if not BHASHINI_AUTHORIZATION_TOKEN and not (BHASHINI_USER_ID and BHASHINI_API_KEY):
        missing.append("BHASHINI_AUTHORIZATION_TOKEN (or BHASHINI_USER_ID + BHASHINI_API_KEY)")

    asr_langs = [lang for lang, sid in ASR_SERVICE_IDS.items() if sid]
    tts_langs = [lang for lang, sid in TTS_SERVICE_IDS.items() if sid]
    nmt_pairs = [f"{src}->{tgt}" for (src, tgt), sid in NMT_SERVICE_IDS.items() if sid]

    if not asr_langs:
        missing.append("BHASHINI_ASR_SERVICE_ID_EN/HI/GU")
    if not tts_langs:
        missing.append("BHASHINI_TTS_SERVICE_ID_EN/HI/GU")

    available = bool(
        BHASHINI_INFERENCE_URL
        and (BHASHINI_AUTHORIZATION_TOKEN or (BHASHINI_USER_ID and BHASHINI_API_KEY))
        and (asr_langs or tts_langs)
    )
    return {
        "available": available,
        "asr_languages": asr_langs,
        "tts_languages": tts_langs,
        "nmt_pairs": nmt_pairs,
        "missing_config": missing,
        "fallback_mode": "bhashini_live" if available else "text_only",
    }


def _build_headers() -> dict[str, str]:
    if not BHASHINI_INFERENCE_URL:
        raise BhashiniConfigError("BHASHINI_INFERENCE_URL is not configured.")
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if BHASHINI_AUTHORIZATION_TOKEN:
        headers["Authorization"] = BHASHINI_AUTHORIZATION_TOKEN
    elif BHASHINI_USER_ID and BHASHINI_API_KEY:
        headers["userID"] = BHASHINI_USER_ID
        headers["ulcaApiKey"] = BHASHINI_API_KEY
    else:
        raise BhashiniConfigError(
            "BHASHINI authentication credentials are not configured. Falling back to text-only mode."
        )
    return headers


async def _call_pipeline(payload: dict[str, Any]) -> dict[str, Any]:
    headers = _build_headers()
    try:
        async with httpx.AsyncClient(timeout=BHASHINI_TIMEOUT) as client:
            resp = await client.post(BHASHINI_INFERENCE_URL, json=payload, headers=headers)
            resp.raise_for_status()
            return resp.json()
    except BhashiniConfigError:
        raise
    except httpx.TimeoutException as exc:
        logger.warning("BHASHINI request timed out")
        raise BhashiniRequestError("BHASHINI service timed out.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("BHASHINI request failed: %s", type(exc).__name__)
        raise BhashiniRequestError("BHASHINI service is currently unavailable.") from exc


async def speech_to_text(audio_bytes: bytes, language: str, audio_format: str = "webm") -> str:
    """Transcribe patient voice audio via BHASHINI ASR pipeline."""
    service_id = ASR_SERVICE_IDS.get(language)
    if not service_id:
        raise BhashiniConfigError(
            f"BHASHINI ASR service ID for language '{language}' is not configured."
        )
    if not audio_bytes:
        raise BhashiniRequestError("Recorded audio is empty.")

    audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
    payload = {
        "pipelineTasks": [
            {
                "taskType": "asr",
                "config": {
                    "language": {"sourceLanguage": language},
                    "serviceId": service_id,
                    "audioFormat": audio_format,
                },
            }
        ],
        "inputData": {
            "audio": [{"audioContent": audio_b64}],
        },
    }
    data = await _call_pipeline(payload)
    try:
        text = data["pipelineResponse"][0]["output"][0]["source"]
        return str(text).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise BhashiniRequestError("Unexpected BHASHINI ASR response format.") from exc


async def text_to_speech(text: str, language: str) -> tuple[str, str]:
    """Synthesize assistant response audio via BHASHINI TTS pipeline. Returns (base64_audio, format)."""
    service_id = TTS_SERVICE_IDS.get(language)
    if not service_id:
        raise BhashiniConfigError(
            f"BHASHINI TTS service ID for language '{language}' is not configured."
        )

    payload = {
        "pipelineTasks": [
            {
                "taskType": "tts",
                "config": {
                    "language": {"sourceLanguage": language},
                    "serviceId": service_id,
                    "gender": "female",
                },
            }
        ],
        "inputData": {
            "input": [{"source": text}],
        },
    }
    data = await _call_pipeline(payload)
    try:
        audio_b64 = data["pipelineResponse"][0]["audio"][0]["audioContent"]
        return str(audio_b64), "wav"
    except (KeyError, IndexError, TypeError) as exc:
        raise BhashiniRequestError("Unexpected BHASHINI TTS response format.") from exc


async def translate_text(text: str, source_language: str, target_language: str) -> str:
    """Translate text via BHASHINI NMT pipeline."""
    if source_language == target_language:
        return text
    service_id = NMT_SERVICE_IDS.get((source_language, target_language))
    if not service_id:
        raise BhashiniConfigError(
            f"BHASHINI NMT service ID for '{source_language}->{target_language}' is not configured."
        )

    payload = {
        "pipelineTasks": [
            {
                "taskType": "translation",
                "config": {
                    "language": {
                        "sourceLanguage": source_language,
                        "targetLanguage": target_language,
                    },
                    "serviceId": service_id,
                },
            }
        ],
        "inputData": {
            "input": [{"source": text}],
        },
    }
    data = await _call_pipeline(payload)
    try:
        translated = data["pipelineResponse"][0]["output"][0]["target"]
        return str(translated).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise BhashiniRequestError("Unexpected BHASHINI translation response format.") from exc
