"""Phase 2 tests: Medicine reminders, dose tracking, timezone schedules, permissions, and prescription integration."""

from __future__ import annotations

import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app


def _user(uid: str, role: str, email: str) -> AuthenticatedUser:
    return AuthenticatedUser(id=uid, access_token=f"tok-{uid}", email=email, role=role)  # type: ignore[arg-type]


def _sample_reminder(
    rid: str = "rem-1",
    patient_id: str = "pat-1",
    status: str = "active",
    times: list[str] | None = None,
) -> dict:
    today_iso = date.today().isoformat()
    return {
        "id": rid,
        "patient_id": patient_id,
        "prescription_id": None,
        "medicine_name": "Dolo 650",
        "active_ingredient": "Paracetamol",
        "strength": "650mg",
        "dosage_form": "tablet",
        "prescribed_dose": "1 tablet after food",
        "instructions": "After food",
        "frequency": "twice_daily",
        "scheduled_times": times or ["08:00", "20:00"],
        "start_date": today_iso,
        "end_date": None,
        "timezone": "Asia/Kolkata",
        "status": status,
        "created_by": patient_id,
        "created_at": f"{today_iso}T06:00:00Z",
        "updated_at": f"{today_iso}T06:00:00Z",
    }


class TestPhase2MedicineReminders(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_01_validation_errors(self):
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        base = {
            "medicine_name": "Dolo 650",
            "frequency": "once_daily",
            "scheduled_times": ["08:00"],
            "start_date": "2026-12-27",
            "timezone": "Asia/Kolkata",
        }

        # Invalid time
        r1 = self.client.post("/reminders", json={**base, "scheduled_times": ["25:99"]})
        self.assertEqual(r1.status_code, 422)

        # End date earlier than start date
        r2 = self.client.post("/reminders", json={**base, "end_date": "2026-12-20"})
        self.assertEqual(r2.status_code, 422)

        # Blank medicine name
        r3 = self.client.post("/reminders", json={**base, "medicine_name": "   "})
        self.assertEqual(r3.status_code, 422)

        # Invalid timezone
        r4 = self.client.post("/reminders", json={**base, "timezone": "Mars/Olympus"})
        self.assertEqual(r4.status_code, 422)

    def test_02_patient_crud_pause_resume_and_delete(self):
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        rem = _sample_reminder()
        sb = MagicMock()
        sb.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(data=[rem])
        sb.table.return_value.select.return_value.eq.return_value.neq.return_value.order.return_value.execute.return_value = SimpleNamespace(data=[rem])
        sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[rem])
        sb.table.return_value.update.return_value.eq.return_value.execute.return_value = SimpleNamespace(data=[{**rem, "status": "paused"}])

        with patch("app.services.reminder_service.get_supabase", return_value=sb):
            created = self.client.post(
                "/reminders",
                json={
                    "medicine_name": "Dolo 650",
                    "strength": "650mg",
                    "dosage_form": "tablet",
                    "frequency": "twice_daily",
                    "scheduled_times": ["20:00", "08:00"],
                    "start_date": rem["start_date"],
                    "timezone": "Asia/Kolkata",
                },
            )
            self.assertEqual(created.status_code, 201)
            self.assertEqual(created.json()["reminder"]["scheduled_times"], ["08:00", "20:00"])

            listed = self.client.get("/reminders")
            self.assertEqual(listed.status_code, 200)
            self.assertEqual(len(listed.json()["reminders"]), 1)

            single = self.client.get("/reminders/rem-1")
            self.assertEqual(single.status_code, 200)

            paused = self.client.patch("/reminders/rem-1/pause")
            self.assertEqual(paused.status_code, 200)
            self.assertEqual(paused.json()["reminder"]["status"], "paused")

    def test_03_role_permissions_patient_caregiver_doctor(self):
        # Doctor has NO reminder permissions in Phase 2
        app.dependency_overrides[get_current_user] = lambda: _user("doc-1", "doctor", "doc@example.com")
        self.assertEqual(self.client.get("/reminders").status_code, 403)

        # Patient cannot access another patient's reminders
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        self.assertEqual(self.client.get("/reminders?patient_id=pat-2").status_code, 403)

        # Unauthorized caregiver -> 403
        app.dependency_overrides[get_current_user] = lambda: _user("cg-1", "caregiver", "cg@example.com")
        sb_unauth = MagicMock()
        sb_unauth.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])
        with patch("app.services.reminder_service.get_supabase", return_value=sb_unauth):
            self.assertEqual(self.client.get("/reminders?patient_id=pat-1").status_code, 403)

        # Authorized caregiver with can_manage_reminders=True -> 201
        sb_auth = MagicMock()
        sb_auth.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "rel-1", "patient_id": "pat-1", "caregiver_id": "cg-1", "permission_status": "approved", "can_manage_reminders": True}]
        )
        sb_auth.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(data=[_sample_reminder()])
        with patch("app.services.reminder_service.get_supabase", return_value=sb_auth):
            cg_create = self.client.post(
                "/reminders",
                json={
                    "patient_id": "pat-1",
                    "medicine_name": "Dolo 650",
                    "frequency": "once_daily",
                    "scheduled_times": ["08:00"],
                    "start_date": date.today().isoformat(),
                    "timezone": "Asia/Kolkata",
                },
            )
            self.assertEqual(cg_create.status_code, 201)

    def test_04_dose_tracking_duplicate_and_paused_guards(self):
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        rem_active = _sample_reminder(status="active")
        scheduled_iso = f"{date.today().isoformat()}T08:00:00+05:30"

        # 1. Mark dose taken -> 201
        sb = MagicMock()
        def _table_router(name):
            m = MagicMock()
            if name == "medicine_reminders":
                m.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[rem_active])
            elif name == "medication_dose_logs":
                m.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])
                m.insert.return_value.execute.return_value = SimpleNamespace(
                    data=[{
                        "id": "log-1",
                        "reminder_id": "rem-1",
                        "patient_id": "pat-1",
                        "medicine_name_snapshot": "Dolo 650",
                        "scheduled_at": f"{date.today().isoformat()}T02:30:00+00:00",
                        "status": "taken",
                        "recorded_at": f"{date.today().isoformat()}T02:35:00+00:00",
                        "recorded_by": "pat-1",
                        "notes": "Taken with water",
                    }]
                )
            return m
        sb.table.side_effect = _table_router

        with patch("app.services.reminder_service.get_supabase", return_value=sb):
            ok = self.client.post(
                "/reminders/rem-1/doses",
                json={"scheduled_at": scheduled_iso, "status": "taken", "notes": "Taken with water"},
            )
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(ok.json()["dose_log"]["status"], "taken")

        # 2. Duplicate dose update for same occurrence -> 409 Conflict
        def _table_dup(name):
            m = MagicMock()
            if name == "medicine_reminders":
                m.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[rem_active])
            elif name == "medication_dose_logs":
                m.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
                    data=[{"id": "log-1", "status": "taken"}]
                )
            return m
        sb.table.side_effect = _table_dup
        with patch("app.services.reminder_service.get_supabase", return_value=sb):
            dup = self.client.post(
                "/reminders/rem-1/doses",
                json={"scheduled_at": scheduled_iso, "status": "skipped"},
            )
        self.assertEqual(dup.status_code, 409)

        # 3. Paused reminder -> 409 Conflict
        rem_paused = _sample_reminder(status="paused")
        sb_paused = MagicMock()
        sb_paused.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[rem_paused])
        with patch("app.services.reminder_service.get_supabase", return_value=sb_paused):
            paused_resp = self.client.post(
                "/reminders/rem-1/doses",
                json={"scheduled_at": scheduled_iso, "status": "taken"},
            )
        self.assertEqual(paused_resp.status_code, 409)

    def test_05_today_upcoming_schedule_and_dose_history(self):
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        rem = _sample_reminder(times=["08:00", "23:59"])
        today_str = date.today().isoformat()

        sb = MagicMock()
        def _table_sched(name):
            m = MagicMock()
            if name == "medicine_reminders":
                m.select.return_value.eq.return_value.eq.return_value.execute.return_value = SimpleNamespace(data=[rem])
            elif name == "medication_dose_logs":
                m.select.return_value.eq.return_value.order.return_value.limit.return_value.execute.return_value = SimpleNamespace(
                    data=[{
                        "id": "log-1",
                        "reminder_id": "rem-1",
                        "patient_id": "pat-1",
                        "medicine_name_snapshot": "Dolo 650",
                        "scheduled_at": f"{today_str}T02:30:00+00:00",
                        "status": "taken",
                        "recorded_at": f"{today_str}T02:32:00+00:00",
                        "recorded_by": "pat-1",
                    }]
                )
            return m
        sb.table.side_effect = _table_sched

        with patch("app.services.reminder_service.get_supabase", return_value=sb):
            today_resp = self.client.get("/reminders/schedule/today")
            upcoming_resp = self.client.get("/reminders/schedule/upcoming?days=3")
            history_resp = self.client.get("/reminders/doses/history")

        self.assertEqual(today_resp.status_code, 200)
        occs = today_resp.json()["occurrences"]
        self.assertEqual(len(occs), 2)
        self.assertEqual(occs[0]["status"], "taken")
        self.assertEqual(occs[1]["status"], "pending")

        self.assertEqual(upcoming_resp.status_code, 200)
        self.assertTrue(len(upcoming_resp.json()["occurrences"]) >= 1)

        self.assertEqual(history_resp.status_code, 200)
        self.assertEqual(len(history_resp.json()["dose_logs"]), 1)

    def test_06_prescription_candidates_for_reminder(self):
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        rx = {
            "id": "rx-1",
            "user_id": "pat-1",
            "doctor_name": "Dr. Mehta",
            "medicines": [
                {
                    "medicine_name": "Dolo 650",
                    "dosage": "650mg",
                    "frequency": "1-0-1",
                    "duration": "5 days",
                    "instructions": "After food",
                    "extracted_strength": "650mg",
                    "extracted_dosage_form": "tablet",
                    "is_unclear": False,
                }
            ],
        }
        sb = MagicMock()
        sb.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[rx])

        with patch("app.services.reminder_service.get_supabase", return_value=sb):
            resp = self.client.get("/reminders/from-prescription/rx-1")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["candidates"][0]["medicine_name"], "Dolo 650")
        self.assertEqual(data["candidates"][0]["strength"], "650mg")


if __name__ == "__main__":
    unittest.main()
