from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    language: Literal["en", "hi", "gu"] = "en"
    conversation_id: str | None = None
    prescription_id: str | None = None
    history: list[ChatHistoryMessage] = Field(default_factory=list, max_length=20)


class AssistantSourceRef(BaseModel):
    type: Literal["prescription", "medicine_knowledge", "general_safety"]
    title: str
    detail: str = ""
    url: str | None = None


class AssistantPrescriptionSummary(BaseModel):
    id: str
    filename: str = ""
    doctor_name: str = ""
    created_at: str | None = None
    medicine_names: list[str] = Field(default_factory=list)


class AssistantChatResponse(BaseModel):
    success: bool = True
    user_message: str
    assistant_response: str
    language: str
    conversation_id: str
    relevant_sources: list[AssistantSourceRef] = Field(default_factory=list)
    safety_warning: str | None = None
    prescriptions_checked: int = 0
    available_prescriptions: list[AssistantPrescriptionSummary] = Field(default_factory=list)


class VoiceStatusResponse(BaseModel):
    available: bool
    asr_languages: list[str] = Field(default_factory=list)
    tts_languages: list[str] = Field(default_factory=list)
    nmt_pairs: list[str] = Field(default_factory=list)
    missing_config: list[str] = Field(default_factory=list)
    fallback_mode: str = "text_only"


class AsrResponse(BaseModel):
    success: bool = True
    text: str
    language: str


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=3000)
    language: Literal["en", "hi", "gu"] = "en"


class TtsResponse(BaseModel):
    success: bool = True
    audio_base64: str
    audio_format: str = "wav"
    language: str


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=3000)
    source_language: Literal["en", "hi", "gu"]
    target_language: Literal["en", "hi", "gu"]


class TranslateResponse(BaseModel):
    success: bool = True
    translated_text: str
    source_language: str
    target_language: str
