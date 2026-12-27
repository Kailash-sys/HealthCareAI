"""Comprehensive integration tests for Medicine Knowledge Service, Groq LLM, and AI Prescription Reader."""

from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.services import medicine_dataset, medicine_sources


def _mock_user() -> AuthenticatedUser:
    return AuthenticatedUser(id="test-user-123", access_token="test-token")


def _sample_fda_label(
    brand: str,
    generic: str,
    substances: list[str],
    route: str = "ORAL",
    strength_text: str = "500 mg",
    set_id: str = "set-123",
    indications: str = "For temporary relief of minor aches and pains.",
    boxed_warning: str | None = None,
    overdosage: str | None = "Seek emergency medical help or contact Poison Control immediately.",
) -> dict:
    label = {
        "set_id": set_id,
        "effective_time": "20250101",
        "openfda": {
            "brand_name": [brand],
            "generic_name": [generic],
            "substance_name": substances,
            "manufacturer_name": ["Sample Pharma Inc"],
            "route": [route],
            "product_type": ["HUMAN OTC DRUG"],
        },
        "dosage_forms_and_strengths": [strength_text],
        "indications_and_usage": [indications],
        "warnings": ["Do not exceed recommended dose."],
        "contraindications": ["Known hypersensitivity to active ingredient."],
        "adverse_reactions": ["Common: nausea, mild stomach upset. Serious: severe allergic reaction."],
        "dosage_and_administration": ["Take as directed on label."],
        "storage_and_handling": ["Store at room temperature 20-25C."],
    }
    if boxed_warning:
        label["boxed_warning"] = [boxed_warning]
    if overdosage:
        label["overdosage"] = [overdosage]
    return label


class TestMedicineKnowledgeAndPrescriptionIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        app.dependency_overrides[get_current_user] = _mock_user
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        app.dependency_overrides.clear()

    def setUp(self) -> None:
        medicine_sources.clear_cache()

    def _mock_groq_success(self, *args, **kwargs):
        return (
            {
                "summary": "Simple summary based strictly on retrieved data.",
                "what_it_is_used_for": "Used for pain/fever relief per label.",
                "active_ingredients_explained": "Contains active ingredient as listed.",
                "safety_warnings_explained": "Follow label warnings carefully.",
                "common_side_effects": ["nausea", "mild stomach upset"],
                "serious_side_effects": ["severe allergic reaction"],
                "contraindications_explained": "Avoid if allergic.",
                "storage_instructions_explained": "Store at room temperature.",
                "emergency_and_overdose_explained": "Seek emergency help if overdose occurs.",
                "missing_information": [],
                "verification_note": "Check verification status.",
                "source_references": ["https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=set-123"],
                "disclaimer": "Informational only; does not replace doctor instructions.",
            },
            None,
        )

    def test_01_search_paracetamol(self):
        label = _sample_fda_label("TYLENOL", "ACETAMINOPHEN", ["ACETAMINOPHEN"], strength_text="500 mg", set_id="para-1")
        with patch("app.services.medicine_sources.us_name", new=AsyncMock(return_value="acetaminophen")), \
             patch("app.services.medicine_sources.find_labels_by_brand", new=AsyncMock(return_value=[])), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(return_value=[label])):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "Paracetamol", "include_explanation": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["query"], "Paracetamol")
        self.assertIn("ACETAMINOPHEN", data["active_ingredients"])
        self.assertTrue(len(data["source_urls"]) >= 1)

    def test_02_search_acetaminophen(self):
        label = _sample_fda_label("TYLENOL", "ACETAMINOPHEN", ["ACETAMINOPHEN"], strength_text="500 mg", set_id="aceta-1")
        with patch("app.services.medicine_sources.us_name", new=AsyncMock(return_value="acetaminophen")), \
             patch("app.services.medicine_sources.find_labels_by_brand", new=AsyncMock(return_value=[])), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(return_value=[label])):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "Acetaminophen", "include_explanation": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["match_status"], "verified")
        self.assertEqual(data["match_confidence"], "high")

    def test_03_search_dolo_650(self):
        label = _sample_fda_label("TYLENOL", "ACETAMINOPHEN", ["ACETAMINOPHEN"], strength_text="650 mg", set_id="dolo-650")
        with patch("app.services.medicine_sources.us_name", new=AsyncMock(return_value="acetaminophen")), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(return_value=[label])):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "Dolo 650", "include_explanation": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("dolo 650", (data["matched_product"] or "").lower())
        self.assertIn("650mg", data["strength"])
        self.assertEqual(data["country"], "India")

    def test_04_search_urimax_d_never_silently_returns_jalyn(self):
        jalyn_label = _sample_fda_label(
            "JALYN",
            "DUTASTERIDE AND TAMSULOSIN HYDROCHLORIDE",
            ["DUTASTERIDE", "TAMSULOSIN HYDROCHLORIDE"],
            strength_text="0.5 mg / 0.4 mg",
            set_id="jalyn-1",
        )
        with patch("app.services.medicine_sources.us_name", new=AsyncMock(side_effect=["tamsulosin", "dutasteride"])), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(return_value=[jalyn_label])):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "Urimax D", "include_explanation": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("urimax d", (data["matched_product"] or "").lower())
        self.assertNotEqual((data["matched_product"] or "").upper(), "JALYN")
        self.assertEqual(data["match_status"], "possible")
        self.assertTrue(any("JALYN" in w for w in data["warnings"]))
        self.assertTrue(any(c["field"] == "matched_product" for c in data["source_conflicts"]))

    def test_05_search_multiple_active_ingredients(self):
        label = _sample_fda_label(
            "AUGMENTIN",
            "AMOXICILLIN AND CLAVULANATE POTASSIUM",
            ["AMOXICILLIN", "CLAVULANATE POTASSIUM"],
            strength_text="500 mg / 125 mg",
            set_id="aug-1",
        )
        with patch("app.services.medicine_sources.us_name", new=AsyncMock(side_effect=["amoxicillin", "clavulanate"])), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(return_value=[label])):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "Augmentin 625 Duo Tablet", "include_explanation": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(len(data["active_ingredients"]) >= 2)

    def test_06_search_no_matching_records(self):
        with patch("app.services.medicine_sources.us_name", new=AsyncMock(return_value="nonexistentxyz123")), \
             patch("app.services.medicine_sources.find_labels_by_brand", new=AsyncMock(return_value=[])), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(return_value=[])):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "NonExistentMedicineXYZ999", "include_explanation": False})
        self.assertEqual(resp.status_code, 404)

    def test_07_search_ambiguous_medicine_name(self):
        # "Dolo" matches multiple strengths/compositions in Indian dataset
        resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "Dolo", "include_explanation": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["match_status"], "unverified")
        self.assertIsNone(data["matched_product"])
        self.assertTrue(len(data["candidates"]) > 1)
        self.assertTrue(any("Multiple distinct products" in w for w in data["warnings"]))

    def test_08_incomplete_source_data(self):
        sparse_label = {
            "set_id": "sparse-1",
            "openfda": {
                "brand_name": ["SPARSEMED"],
                "generic_name": ["SPARSEMED"],
                "substance_name": ["SPARSEMED"],
                "route": ["ORAL"],
            },
            "indications_and_usage": ["Used for mild symptoms."],
        }
        with patch("app.services.medicine_dataset.search", return_value=[]), \
             patch("app.services.medicine_sources.us_name", new=AsyncMock(return_value="sparsemed")), \
             patch("app.services.medicine_sources.find_labels_by_brand", new=AsyncMock(return_value=[sparse_label])):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "SparseMed", "include_explanation": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("boxed_warnings", data["missing_fields"])
        self.assertIn("contraindications", data["missing_fields"])
        self.assertIn("emergency_info", data["missing_fields"])

    def test_09_groq_explanation_endpoint(self):
        from app.schemas.medicine_knowledge import MedicineAIExplanation
        mock_exp = MedicineAIExplanation(**self._mock_groq_success()[0])
        with patch("app.routers.medicine_knowledge.generate_medicine_explanation", new=AsyncMock(return_value=(mock_exp, None))):
            resp = self.client.post(
                "/medicine-knowledge/explain",
                json={
                    "medicine_info": {
                        "query": "Paracetamol",
                        "matched_product": "Acetaminophen",
                        "match_status": "verified",
                        "used_for": "Pain and fever",
                    }
                },
            )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsNotNone(data["ai_explanation"])
        self.assertEqual(data["ai_explanation"]["summary"], "Simple summary based strictly on retrieved data.")

    def test_10_11_12_prescription_read_multi_unclear_and_strength_mismatch(self):
        mock_qwen_output = {
            "success": True,
            "filename": "rx.jpg",
            "extracted_text": "Dolo 999mg 1-0-1\nParacetamol 500mg OD\nUNCLEAR",
            "patient_name": "John Doe",
            "doctor_name": "Dr. Smith",
            "medicines": [
                {
                    "medicine_name": "Dolo 650",
                    "dosage": "999mg tablet",
                    "frequency": "1-0-1",
                    "duration": "5 days",
                    "instructions": "After food",
                    "is_unclear": False,
                },
                {
                    "medicine_name": "Paracetamol",
                    "dosage": "500mg",
                    "frequency": "Once daily",
                    "duration": "3 days",
                    "instructions": "If fever",
                    "is_unclear": False,
                },
                {
                    "medicine_name": "UNCLEAR",
                    "dosage": "UNCLEAR",
                    "frequency": "UNCLEAR",
                    "duration": "UNCLEAR",
                    "instructions": "UNCLEAR",
                    "is_unclear": True,
                },
            ],
            "other_instructions": ["Drink plenty of water"],
        }

        label_650 = _sample_fda_label("TYLENOL", "ACETAMINOPHEN", ["ACETAMINOPHEN"], strength_text="650 mg", set_id="dolo-650")
        label_500 = _sample_fda_label("TYLENOL", "ACETAMINOPHEN", ["ACETAMINOPHEN"], strength_text="500 mg", set_id="para-500")

        mock_supabase = MagicMock()
        mock_supabase.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(
            data=[{
                "id": "rx-uuid-1",
                "filename": "rx.jpg",
                "patient_name": "John Doe",
                "doctor_name": "Dr. Smith",
                "extracted_text": mock_qwen_output["extracted_text"],
                "other_instructions": mock_qwen_output["other_instructions"],
                "created_at": "2026-12-27T07:30:00Z",
            }]
        )
        # Ensure saved row echoes back the enriched medicines passed into insert()
        def _capture_insert(payload):
            mock_supabase.table.return_value.insert.return_value.execute.return_value.data[0]["medicines"] = payload["medicines"]
            return mock_supabase.table.return_value.insert.return_value
        mock_supabase.table.return_value.insert.side_effect = _capture_insert

        from app.schemas.medicine_knowledge import MedicineAIExplanation
        mock_exp = MedicineAIExplanation(**self._mock_groq_success()[0])

        with patch("app.routers.prescription.extract_prescription_with_qwen", return_value=mock_qwen_output), \
             patch("app.routers.prescription.get_supabase", return_value=mock_supabase), \
             patch("app.services.medicine_sources.us_name", new=AsyncMock(return_value="acetaminophen")), \
             patch("app.services.medicine_sources.find_labels_by_brand", new=AsyncMock(return_value=[])), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(side_effect=[[label_650], [label_500]])), \
             patch("app.services.prescription_enrichment_service.generate_medicine_explanation", new=AsyncMock(return_value=(mock_exp, None))):
            resp = self.client.post(
                "/prescription/read",
                files={"file": ("rx.jpg", b"fake-jpeg-bytes", "image/jpeg")},
            )

        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(len(data["medicines"]), 3)

        # Item 0: Dolo 650 with prescribed 999mg -> strength mismatch flagged!
        item0 = data["medicines"][0]
        self.assertEqual(item0["prescribed_instructions"]["prescribed_frequency"], "1-0-1")
        self.assertFalse(item0["strength_match"])
        self.assertTrue(any("strength" in w.lower() for w in item0["verification_warnings"]))
        self.assertIsNotNone(item0["reference_medicine_info"])
        self.assertIsNotNone(item0["ai_explanation"])

        # Item 1: Paracetamol 500mg -> strength matches
        item1 = data["medicines"][1]
        self.assertTrue(item1["strength_match"])

        # Item 2: UNCLEAR -> skipped lookup, no reference_medicine_info, flagged
        item2 = data["medicines"][2]
        self.assertTrue(item2["is_unclear"])
        self.assertIsNone(item2["reference_medicine_info"])
        self.assertTrue(any("unclear" in w.lower() for w in item2["verification_warnings"]))

    def test_13_external_api_unavailable_graceful_fallback(self):
        # Indian dataset matches Dolo 650, openFDA raises SourceRequestError -> still returns 200 with composition
        with patch("app.services.medicine_sources.us_name", new=AsyncMock(return_value="acetaminophen")), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(side_effect=medicine_sources.SourceRequestError("openFDA timeout"))):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "Dolo 650", "include_explanation": False})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("dolo 650", (data["matched_product"] or "").lower())
        self.assertEqual(data["match_status"], "unverified")
        self.assertTrue(any("unavailable" in w.lower() for w in data["warnings"]))

    def test_14_groq_api_unavailable_fallback(self):
        label = _sample_fda_label("TYLENOL", "ACETAMINOPHEN", ["ACETAMINOPHEN"], strength_text="500 mg", set_id="aceta-1")
        with patch("app.services.medicine_sources.us_name", new=AsyncMock(return_value="acetaminophen")), \
             patch("app.services.medicine_sources.find_labels_by_brand", new=AsyncMock(return_value=[])), \
             patch("app.services.medicine_sources.find_labels_by_ingredients", new=AsyncMock(return_value=[label])), \
             patch("app.services.groq_service.GROQ_API_KEY", None):
            resp = self.client.post("/medicine-knowledge/search", json={"medicine_name": "Acetaminophen", "include_explanation": True})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsNone(data["ai_explanation"])
        self.assertEqual(data["match_status"], "verified")
        self.assertTrue(any("groq" in w.lower() for w in data["warnings"]))


if __name__ == "__main__":
    unittest.main()
