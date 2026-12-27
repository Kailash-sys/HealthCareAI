"""Comprehensive tests for AI Health Assistant, Prescription/Medicine integration, and BHASHINI."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app


def _mock_user() -> AuthenticatedUser:
    return AuthenticatedUser(id="patient-user-1", access_token="valid-token")


def _mock_supabase_with_prescriptions(rows: list[dict]):
    mock_sb = MagicMock()
    query = mock_sb.table.return_value.select.return_value.eq.return_value.order.return_value.limit.return_value
    query.execute.return_value = SimpleNamespace(data=rows)
    return mock_sb


SAMPLE_RX = {
    "id": "rx-101",
    "user_id": "patient-user-1",
    "filename": "rx_march.jpg",
    "doctor_name": "Dr. Mehta",
    "created_at": "2026-12-20T10:00:00Z",
    "medicines": [
        {
            "medicine_name": "Dolo 650",
            "dosage": "650mg",
            "frequency": "1-0-1",
            "duration": "3 days",
            "instructions": "After food",
            "is_unclear": False,
        }
    ],
    "other_instructions": ["Drink plenty of fluids"],
}


class TestAIHealthAssistant(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def setUp(self) -> None:
        app.dependency_overrides[get_current_user] = _mock_user

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_01_english_general_health_and_emergency_detection(self):
        mock_sb = _mock_supabase_with_prescriptions([])
        with patch("app.services.assistant_service.get_supabase", return_value=mock_sb), \
             patch("app.services.assistant_service.chat_completion_async", new=AsyncMock(return_value=("Diabetes is a condition where blood sugar stays high.", None))):
            resp = self.client.post("/assistant/chat", json={"message": "What is diabetes?", "language": "en"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["language"], "en")
        self.assertIn("Diabetes", data["assistant_response"])
        self.assertIsNone(data["safety_warning"])

        # Emergency symptom check
        with patch("app.services.assistant_service.get_supabase", return_value=mock_sb), \
             patch("app.services.assistant_service.chat_completion_async", new=AsyncMock(return_value=("Please seek emergency medical care immediately.", None))):
            resp2 = self.client.post("/assistant/chat", json={"message": "I have severe chest pain", "language": "en"})
        self.assertEqual(resp2.status_code, 200)
        self.assertIn("emergency", resp2.json()["safety_warning"].lower())

    def test_02_hindi_conversation(self):
        mock_sb = _mock_supabase_with_prescriptions([])
        with patch("app.services.assistant_service.get_supabase", return_value=mock_sb), \
             patch("app.services.assistant_service.chat_completion_async", new=AsyncMock(return_value=("मधुमेह एक ऐसी स्थिति है जिसमें रक्त शर्करा बढ़ जाती है।", None))):
            resp = self.client.post("/assistant/chat", json={"message": "मधुमेह क्या है?", "language": "hi"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["language"], "hi")
        self.assertIn("मधुमेह", resp.json()["assistant_response"])

    def test_03_gujarati_conversation(self):
        mock_sb = _mock_supabase_with_prescriptions([])
        with patch("app.services.assistant_service.get_supabase", return_value=mock_sb), \
             patch("app.services.assistant_service.chat_completion_async", new=AsyncMock(return_value=("ડાયાબિટીસમાં લોહીમાં શર્કરાનું પ્રમાણ વધી જાય છે.", None))):
            resp = self.client.post("/assistant/chat", json={"message": "ડાયાબિટીસ શું છે?", "language": "gu"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["language"], "gu")
        self.assertIn("ડાયાબિટીસ", resp.json()["assistant_response"])

    def test_04_prescription_explanation_and_medicine_knowledge_followup(self):
        mock_sb = _mock_supabase_with_prescriptions([SAMPLE_RX])
        from app.schemas.medicine_knowledge import MedicineKnowledgeResponse
        mock_med_info = MedicineKnowledgeResponse(
            query="Dolo 650",
            matched_product="Dolo 650 Tablet",
            match_status="possible",
            match_confidence="medium",
            active_ingredients=["Paracetamol / Acetaminophen"],
            strength=["650mg"],
            used_for="Fever and mild to moderate pain relief.",
            source_urls=["https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=dolo-650"],
        )

        with patch("app.services.assistant_service.get_supabase", return_value=mock_sb), \
             patch("app.services.assistant_service.get_medicine_information_async", new=AsyncMock(return_value=mock_med_info)), \
             patch("app.services.assistant_service.chat_completion_async", new=AsyncMock(return_value=("Your latest prescription from Dr. Mehta lists Dolo 650 (1-0-1 for 3 days after food).", None))):
            resp = self.client.post(
                "/assistant/chat",
                json={
                    "message": "Explain my latest prescription and Dolo 650 precautions",
                    "language": "en",
                    "history": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello!"}],
                },
            )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["prescriptions_checked"], 1)
        source_types = [s["type"] for s in data["relevant_sources"]]
        self.assertIn("prescription", source_types)
        self.assertIn("medicine_knowledge", source_types)

    def test_05_unauthorized_and_missing_prescription_access(self):
        # Unauthenticated request -> 401
        app.dependency_overrides.clear()
        unauth = self.client.post("/assistant/chat", json={"message": "Hello", "language": "en"})
        self.assertEqual(unauth.status_code, 401)

        # Authenticated user requesting another user's / nonexistent prescription_id -> 404
        app.dependency_overrides[get_current_user] = _mock_user
        mock_sb = _mock_supabase_with_prescriptions([SAMPLE_RX])
        with patch("app.services.assistant_service.get_supabase", return_value=mock_sb):
            resp = self.client.post(
                "/assistant/chat",
                json={"message": "Explain this", "language": "en", "prescription_id": "other-user-rx-999"},
            )
        self.assertEqual(resp.status_code, 404)

    def test_06_groq_failure_graceful_fallback(self):
        mock_sb = _mock_supabase_with_prescriptions([SAMPLE_RX])
        with patch("app.services.assistant_service.get_supabase", return_value=mock_sb), \
             patch("app.services.assistant_service.get_medicine_information_async", new=AsyncMock(side_effect=Exception("skip"))), \
             patch("app.services.assistant_service.chat_completion_async", new=AsyncMock(return_value=(None, "Groq API key is not configured."))):
            resp = self.client.post("/assistant/chat", json={"message": "Explain my latest prescription", "language": "en"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("Dolo 650", data["assistant_response"])
        self.assertIn("Groq", data["safety_warning"])

    def test_07_bhashini_asr_tts_and_missing_credentials(self):
        # Missing credentials -> voice/status reports text_only and ASR returns 503
        status_resp = self.client.get("/assistant/voice/status")
        self.assertEqual(status_resp.status_code, 200)
        self.assertFalse(status_resp.json()["available"])
        self.assertEqual(status_resp.json()["fallback_mode"], "text_only")

        asr_missing = self.client.post(
            "/assistant/voice/asr",
            files={"file": ("voice.webm", b"fake-audio", "audio/webm")},
            data={"language": "hi"},
        )
        self.assertEqual(asr_missing.status_code, 503)

        # Unsupported language -> 422
        asr_bad_lang = self.client.post(
            "/assistant/voice/asr",
            files={"file": ("voice.webm", b"fake-audio", "audio/webm")},
            data={"language": "fr"},
        )
        self.assertEqual(asr_bad_lang.status_code, 422)

        # Mocked BHASHINI ASR & TTS success
        with patch("app.services.bhashini_service.speech_to_text", new=AsyncMock(return_value="मेरी दवा क्या है?")):
            asr_ok = self.client.post(
                "/assistant/voice/asr",
                files={"file": ("voice.webm", b"fake-audio", "audio/webm")},
                data={"language": "hi"},
            )
        self.assertEqual(asr_ok.status_code, 200)
        self.assertEqual(asr_ok.json()["text"], "मेरी दवा क्या है?")

        with patch("app.services.bhashini_service.text_to_speech", new=AsyncMock(return_value=("UklGRg==", "wav"))):
            tts_ok = self.client.post(
                "/assistant/voice/tts",
                json={"text": "Take after food", "language": "en"},
            )
        self.assertEqual(tts_ok.status_code, 200)
        self.assertEqual(tts_ok.json()["audio_base64"], "UklGRg==")


if __name__ == "__main__":
    unittest.main()
