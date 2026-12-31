"""Phase 4 tests: Patient Medicine Verification in Prescription OCR & Reminder gating."""

from __future__ import annotations

import copy
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app


def _user(uid: str, role: str = "patient") -> AuthenticatedUser:
    return AuthenticatedUser(id=uid, access_token=f"tok-{uid}", email=f"{uid}@example.com", role=role)  # type: ignore[arg-type]


class _PrescriptionDB:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows

    def table(self, name: str):
        return _RxTableQuery(self, name)


class _RxTableQuery:
    def __init__(self, db: _PrescriptionDB, table_name: str) -> None:
        self.db = db
        self.table_name = table_name
        self._op = "select"
        self._payload = None
        self._filters: list[tuple[str, object]] = []

    def select(self, *_args):
        self._op = "select"
        return self

    def update(self, payload):
        self._op = "update"
        self._payload = payload
        return self

    def insert(self, payload):
        self._op = "insert"
        self._payload = payload
        return self

    def eq(self, col, val):
        self._filters.append((col, val))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, _n: int):
        return self

    def _matches(self, row: dict) -> bool:
        return all(row.get(c) == v for c, v in self._filters)

    def execute(self):
        if self.table_name != "prescriptions":
            return SimpleNamespace(data=[])
        if self._op == "select":
            return SimpleNamespace(data=[copy.deepcopy(r) for r in self.db.rows if self._matches(r)])
        if self._op == "update":
            updated = []
            for r in self.db.rows:
                if self._matches(r):
                    r.update(copy.deepcopy(self._payload))
                    updated.append(copy.deepcopy(r))
            return SimpleNamespace(data=updated)
        return SimpleNamespace(data=[])


class TestPhase4PrescriptionVerification(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_01_multi_medicine_ocr_initializes_pending_verification(self):
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient")
        mock_qwen = {
            "success": True,
            "filename": "rx.jpg",
            "extracted_text": "Dolo 650\nAzithral 500",
            "patient_name": "Ramesh",
            "doctor_name": "Dr. Mehta",
            "medicines": [
                {"medicine_name": "Dolo 650", "dosage": "650mg", "frequency": "1-0-1", "duration": "3 days", "instructions": "After food", "is_unclear": False},
                {"medicine_name": "Azithral 500", "dosage": "500mg", "frequency": "OD", "duration": "5 days", "instructions": "Before food", "is_unclear": False},
            ],
            "other_instructions": [],
        }
        sb = MagicMock()
        def _capture_insert(payload):
            sb.table.return_value.insert.return_value.execute.return_value.data[0]["medicines"] = payload["medicines"]
            return sb.table.return_value.insert.return_value
        sb.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "rx-1", "filename": "rx.jpg", "patient_name": "Ramesh", "doctor_name": "Dr. Mehta", "extracted_text": mock_qwen["extracted_text"], "other_instructions": [], "created_at": "2026-12-31T03:00:00Z"}]
        )
        sb.table.return_value.insert.side_effect = _capture_insert

        with patch("app.routers.prescription.extract_prescription_with_qwen", return_value=mock_qwen), \
             patch("app.routers.prescription.get_supabase", return_value=sb), \
             patch("app.services.prescription_enrichment_service.get_medicine_information_async", new=AsyncMock(side_effect=Exception("skip"))):
            resp = self.client.post("/prescription/upload", files={"file": ("rx.jpg", b"jpeg", "image/jpeg")})

        self.assertEqual(resp.status_code, 201)
        meds = resp.json()["medicines"]
        self.assertEqual(len(meds), 2)
        for m in meds:
            self.assertEqual(m["verification_status"], "pending_verification")
            self.assertIsNotNone(m["original_ocr_snapshot"])

    def test_02_verify_correct_persist_and_ownership_guards(self):
        db = _PrescriptionDB([
            {
                "id": "rx-1",
                "user_id": "pat-1",
                "filename": "rx.jpg",
                "patient_name": "Ramesh",
                "doctor_name": "Dr. Mehta",
                "extracted_text": "Dolo 650",
                "other_instructions": [],
                "requires_professional_confirmation": True,
                "disclaimer": "Disclaimer",
                "medicines": [
                    {
                        "medicine_name": "Dolo 65",
                        "dosage": "650mg",
                        "frequency": "1-0-1",
                        "duration": "3 days",
                        "instructions": "After food",
                        "is_unclear": True,
                        "verification_status": "pending_verification",
                    },
                    {
                        "medicine_name": "Metformin",
                        "dosage": "500mg",
                        "frequency": "OD",
                        "duration": "30 days",
                        "instructions": "After breakfast",
                        "is_unclear": False,
                        "verification_status": "pending_verification",
                    },
                ],
            }
        ])

        # 1. Another patient cannot verify/modify pat-1's prescription -> 404
        app.dependency_overrides[get_current_user] = lambda: _user("pat-other", "patient")
        with patch("app.routers.prescription.get_supabase", return_value=db):
            other_resp = self.client.patch("/prescription/rx-1/medicines/0/verify", json={"action": "verify"})
        self.assertEqual(other_resp.status_code, 404)

        # 2. Caregiver/Doctor cannot verify patient's prescription -> 403
        app.dependency_overrides[get_current_user] = lambda: _user("cg-1", "caregiver")
        self.assertEqual(
            self.client.patch("/prescription/rx-1/medicines/0/verify", json={"action": "verify"}).status_code,
            403,
        )

        # 3. Owning patient corrects OCR typo ("Dolo 65" -> "Dolo 650") and verifies
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient")
        with patch("app.routers.prescription.get_supabase", return_value=db):
            ver_resp = self.client.patch(
                "/prescription/rx-1/medicines/0/verify",
                json={"action": "verify", "medicine_name": "Dolo 650", "correction_notes": "Fixed OCR missing 0"},
            )
            self.assertEqual(ver_resp.status_code, 200)
            med0 = ver_resp.json()["medicine"]
            self.assertEqual(med0["verification_status"], "verified")
            self.assertTrue(med0["patient_corrected"])
            self.assertEqual(med0["verified_by"], "pat-1")
            self.assertEqual(med0["original_ocr_snapshot"]["medicine_name"], "Dolo 65")

            # 4. Flag second medicine as correction_required
            corr_resp = self.client.patch(
                "/prescription/rx-1/medicines/1/verify",
                json={"action": "request_correction", "correction_notes": "Doctor wrote 850mg"},
            )
            self.assertEqual(corr_resp.status_code, 200)
            self.assertEqual(corr_resp.json()["medicine"]["verification_status"], "correction_required")

            # 5. Persists on GET /prescription/rx-1 (page refresh)
            get_resp = self.client.get("/prescription/rx-1")
            self.assertEqual(get_resp.status_code, 200)
            persisted_meds = get_resp.json()["prescription"]["medicines"]
            self.assertEqual(persisted_meds[0]["verification_status"], "verified")
            self.assertEqual(persisted_meds[1]["verification_status"], "correction_required")

    def test_03_unverified_medicine_cannot_prefill_or_create_reminder(self):
        db = _PrescriptionDB([
            {
                "id": "rx-1",
                "user_id": "pat-1",
                "doctor_name": "Dr. Mehta",
                "medicines": [
                    {
                        "medicine_name": "Dolo 650",
                        "dosage": "650mg",
                        "frequency": "1-0-1",
                        "duration": "3 days",
                        "instructions": "After food",
                        "verification_status": "pending_verification",
                    }
                ],
            }
        ])
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient")

        with patch("app.services.reminder_service.get_supabase", return_value=db):
            # Candidate shows can_prefill=False
            cands = self.client.get("/reminders/from-prescription/rx-1")
            self.assertEqual(cands.status_code, 200)
            self.assertFalse(cands.json()["candidates"][0]["can_prefill"])

            # Creating a prescription-linked reminder for unverified medicine -> 409 Conflict
            blocked = self.client.post(
                "/reminders",
                json={
                    "prescription_id": "rx-1",
                    "medicine_name": "Dolo 650",
                    "frequency": "twice_daily",
                    "scheduled_times": ["08:00", "20:00"],
                    "start_date": "2026-12-31",
                    "timezone": "Asia/Kolkata",
                },
            )
            self.assertEqual(blocked.status_code, 409)


if __name__ == "__main__":
    unittest.main()
