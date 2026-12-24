"""
OCR text cleaning utility adapted from MediScanner.
Removes non-medicine noise words while preserving dosage/strength tokens (e.g., 500mg, 10ml)
so the extractor can surface printed strengths for patient confirmation.
"""

import re

# Words that are usually packaging/instruction noise rather than medicine names
REMOVE_WORDS = {
    "tablet", "tablets",
    "capsule", "capsules",
    "syrup",
    "ip",
    "batch",
    "expiry",
    "exp",
    "mfg",
    "manufactured",
    "mrp",
    "take",
    "after",
    "before",
    "meal",
    "meals",
}

# Keep numeric tokens only when they represent a strength with a unit (e.g., 500mg, 10ml, 250mcg)
STRENGTH_PATTERN = re.compile(r"^\d+(?:\.\d+)?(?:mg|mcg|g|ml|iu|%)$", re.IGNORECASE)


def clean_text(extracted_lines: list[str]) -> list[str]:
    """
    Clean raw OCR text lines into deduplicated tokens while preserving
    alphanumeric medicine names and strength tokens.
    """
    cleaned: list[str] = []

    for line in extracted_lines:
        text = line.lower()
        # Keep letters, digits, spaces, and decimal points/percent for strengths
        text = re.sub(r"[^a-z0-9.% ]", " ", text)
        words = text.split()

        for index, word in enumerate(words):
            word = word.strip(".")
            if not word:
                continue

            # Preserve standalone numbers only if followed by a unit token like "500" + "mg"
            if word.replace(".", "", 1).isdigit():
                next_word = words[index + 1] if index + 1 < len(words) else ""
                if next_word in {"mg", "mcg", "g", "ml", "iu", "%"}:
                    cleaned.append(f"{word}{next_word}")
                continue

            if STRENGTH_PATTERN.match(word):
                cleaned.append(word)
                continue

            if word in REMOVE_WORDS:
                continue

            if len(word) <= 2:
                continue

            cleaned.append(word)

    return list(dict.fromkeys(cleaned))
