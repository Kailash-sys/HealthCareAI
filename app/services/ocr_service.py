"""
OCR service adapted from MediScanner using EasyOCR.
Lazy-loads the EasyOCR reader and returns both detected text and confidence scores
so uncertain extractions can be flagged for patient confirmation.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_reader: Any = None


def _get_reader():
    """Initialize the EasyOCR reader once on first use."""
    global _reader
    if _reader is None:
        import easyocr  # Lazy import so non-OCR endpoints start quickly

        logger.info("Initializing EasyOCR English reader...")
        _reader = easyocr.Reader(["en"], gpu=False)
    return _reader


def extract_text_with_confidence(image_bytes: bytes) -> list[dict[str, Any]]:
    """
    Read text from image bytes using EasyOCR.
    Returns a list of {"text": str, "confidence": float}.
    """
    if not image_bytes:
        return []

    reader = _get_reader()
    results = reader.readtext(image_bytes)

    detections: list[dict[str, Any]] = []
    for detection in results:
        if len(detection) < 3:
            continue
        text = str(detection[1]).strip()
        confidence = float(detection[2])
        if text:
            detections.append({"text": text, "confidence": round(confidence, 4)})

    return detections


def extract_text(image_source: bytes | str) -> list[str]:
    """Convenience helper returning only detected text strings."""
    reader = _get_reader()
    results = reader.readtext(image_source)
    return [str(detection[1]).strip() for detection in results if len(detection) >= 2 and str(detection[1]).strip()]
