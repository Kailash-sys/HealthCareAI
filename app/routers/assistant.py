from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.assistant import (
    AsrResponse,
    AssistantChatRequest,
    AssistantChatResponse,
    TranslateRequest,
    TranslateResponse,
    TtsRequest,
    TtsResponse,
    VoiceStatusResponse,
)
from app.services import bhashini_service
from app.services.assistant_service import PrescriptionAccessError, run_assistant_chat

router = APIRouter(
    prefix="/assistant",
    tags=["AI Health Assistant"],
)

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    status_code=status.HTTP_200_OK,
)
async def assistant_chat(
    payload: AssistantChatRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """
    Multilingual AI Health Assistant chat endpoint.
    Connects to the authenticated user's own prescriptions and Medicine Knowledge Service.
    """
    try:
        return await run_assistant_chat(payload=payload, current_user=current_user)
    except PrescriptionAccessError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get(
    "/voice/status",
    response_model=VoiceStatusResponse,
    status_code=status.HTTP_200_OK,
)
def assistant_voice_status(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Return BHASHINI voice/translation readiness without exposing credentials."""
    return bhashini_service.get_voice_status()


@router.post(
    "/voice/asr",
    response_model=AsrResponse,
    status_code=status.HTTP_200_OK,
)
async def assistant_voice_asr(
    file: UploadFile = File(...),
    language: str = Form("en"),
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Transcribe patient voice audio via BHASHINI ASR."""
    if language not in ("en", "hi", "gu"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unsupported language. Allowed: en, hi, gu.",
        )

    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded audio file is empty.",
        )
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Audio file exceeds the 10 MB limit.",
        )

    ext = Path(file.filename or "audio.webm").suffix.lstrip(".").lower() or "webm"
    try:
        text = await bhashini_service.speech_to_text(
            audio_bytes=audio_bytes,
            language=language,
            audio_format=ext,
        )
        return AsrResponse(success=True, text=text, language=language)
    except bhashini_service.BhashiniConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except bhashini_service.BhashiniRequestError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


@router.post(
    "/voice/tts",
    response_model=TtsResponse,
    status_code=status.HTTP_200_OK,
)
async def assistant_voice_tts(
    payload: TtsRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Convert assistant response text to speech audio via BHASHINI TTS."""
    try:
        audio_b64, audio_fmt = await bhashini_service.text_to_speech(
            text=payload.text,
            language=payload.language,
        )
        return TtsResponse(
            success=True,
            audio_base64=audio_b64,
            audio_format=audio_fmt,
            language=payload.language,
        )
    except bhashini_service.BhashiniConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except bhashini_service.BhashiniRequestError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


@router.post(
    "/translate",
    response_model=TranslateResponse,
    status_code=status.HTTP_200_OK,
)
async def assistant_translate(
    payload: TranslateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Translate text via BHASHINI NMT."""
    try:
        translated = await bhashini_service.translate_text(
            text=payload.text,
            source_language=payload.source_language,
            target_language=payload.target_language,
        )
        return TranslateResponse(
            success=True,
            translated_text=translated,
            source_language=payload.source_language,
            target_language=payload.target_language,
        )
    except bhashini_service.BhashiniConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except bhashini_service.BhashiniRequestError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
