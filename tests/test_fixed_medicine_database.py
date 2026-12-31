"""Tests for Fixed Medicine Knowledge Database (`data/medicine_database.csv`) integration."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.services import fixed_medicine_db


def _mock_user() -> AuthenticatedUser:
    return AuthenticatedUser(id="test-user-1", access_token="tok-1", email="u@example.com", role="patient")


class TestFixedMedicineDatabase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def setUp(self) -> None:
        app.dependency_overrides[get_current_user] = _mock_user

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_01_list_and_lookup_all_csv_medicines_case_and_space_insensitive(self):
        lst = self.client.get("/medicine-knowledge/fixed")
        self.assertEqual(lst.status_code, 200)
        self.assertEqual(lst.json()["count"], 3)

        cases = [
            ("CSV-001", "Augmentin", "  augmentin  ", "Augmentin 625 Tablet", "needs_verification", "unverified"),
            ("CSV-002", "Pan-D", "PAN-D", "Pan-D Capsule", "needs_verification", "unverified"),
            ("CSV-003", "Enzoflam", "  eNzOfLaM ", "Enzoflam Tablet", "partially_verified", "possible"),
        ]
        for med_id, exact_name, alt_case, ocr_variant, expected_verif, expected_match in cases:
            # By fallback medicine_id
            r_id = self.client.get(f"/medicine-knowledge/fixed/{med_id.lower()}")
            self.assertEqual(r_id.status_code, 200)
            self.assertEqual(r_id.json()["medicine_name"], exact_name)
            self.assertEqual(r_id.json()["verification_status"], expected_verif)

            # By name (case-insensitive + extra spaces) via /medicine-knowledge/search
            r_search = self.client.post(
                "/medicine-knowledge/search",
                json={"medicine_name": alt_case, "include_explanation": True},
            )
            self.assertEqual(r_search.status_code, 200)
            data = r_search.json()
            self.assertEqual(data["medicine_id"], med_id)
            self.assertEqual(data["matched_product"], exact_name)
            self.assertEqual(data["match_status"], expected_match)
            self.assertEqual(data["verification_status"], expected_verif)
            self.assertIsNone(data["ai_explanation"])
            self.assertTrue(len(data["active_ingredients"]) >= 2)
            self.assertTrue(bool(data["side_effects"]))
            self.assertTrue(bool(data["overdose_information"]))

            # By prescription-OCR style variant (e.g. "Augmentin 625 Tablet")
            r_ocr = self.client.post(
                "/medicine-knowledge/search",
                json={"medicine_name": ocr_variant, "include_explanation": False},
            )
            self.assertEqual(r_ocr.status_code, 200)
            self.assertEqual(r_ocr.json()["matched_product"], exact_name)

    def test_02_unknown_medicine_in_fixed_endpoint_returns_404(self):
        resp = self.client.get("/medicine-knowledge/fixed/UnknownMedicine999")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json()["detail"], "Medicine not available in local database")

    def test_03_verified_fixed_record_returns_verified_without_external_calls(self):
        sample_verified = [
            {
                "medicine_id": "MED999",
                "medicine_name": "VerifiedTestMed",
                "manufacturer": "Test Pharma",
                "active_ingredient": "Acetaminophen",
                "strength": "500mg",
                "dosage_form": "Tablet",
                "typical_dosage": "Refer to verified product label",
                "how_typically_taken": "Swallow whole with water",
                "usage": "Temporary relief of minor aches and fever",
                "emergency_info": "Seek immediate medical help in case of overdose",
                "storage_and_handling": "Store at 20-25C",
                "safety_warnings": "Do not exceed maximum daily amount",
                "source_name": "DailyMed",
                "source_url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=example",
                "verification_status": "verified",
            }
        ]
        with patch("app.services.fixed_medicine_db.load_fixed_database", return_value=sample_verified):
            resp = self.client.post(
                "/medicine-knowledge/search",
                json={"medicine_name": "verifiedtestmed", "include_explanation": False},
            )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["medicine_id"], "MED999")
        self.assertEqual(data["match_status"], "verified")
        self.assertEqual(data["match_confidence"], "high")
        self.assertEqual(data["verification_status"], "verified")
        self.assertEqual(data["active_ingredients"], ["Acetaminophen"])
        self.assertEqual(data["source_urls"], ["https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=example"])


if __name__ == "__main__":
    unittest.main()
