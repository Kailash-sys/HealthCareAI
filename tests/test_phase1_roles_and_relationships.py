"""Phase 1 tests: Role-based accounts, consent relationships, emergency contacts, and authorization."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app


def _user(uid: str, role: str, email: str) -> AuthenticatedUser:
    return AuthenticatedUser(id=uid, access_token=f"tok-{uid}", email=email, role=role)  # type: ignore[arg-type]


class TestPhase1RolesAndRelationships(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_01_register_and_login_all_three_roles(self):
        for role in ("patient", "caregiver", "doctor"):
            mock_sb = MagicMock()
            mock_sb.auth.sign_up.return_value = SimpleNamespace(
                user=SimpleNamespace(id=f"uid-{role}", email=f"{role}@example.com"),
                session=SimpleNamespace(access_token=f"tok-{role}"),
            )
            mock_sb.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])
            mock_sb.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(data=[{"id": f"uid-{role}", "role": role}])

            with patch("app.routers.auth.get_supabase", return_value=mock_sb):
                reg = self.client.post(
                    "/auth/register",
                    json={
                        "email": f"{role}@example.com",
                        "password": "Password123!",
                        "role": role,
                        "full_name": f"Test {role.title()}",
                        "phone": "9876543210",
                    },
                )
            self.assertEqual(reg.status_code, 200)
            self.assertEqual(reg.json()["role"], role)

            mock_sb.auth.sign_in_with_password.return_value = SimpleNamespace(
                user=SimpleNamespace(
                    id=f"uid-{role}",
                    email=f"{role}@example.com",
                    user_metadata={"role": role, "full_name": f"Test {role.title()}"},
                ),
                session=SimpleNamespace(access_token=f"tok-{role}"),
            )
            with patch("app.routers.auth.get_supabase", return_value=mock_sb), \
                 patch("app.routers.auth.resolve_user_role", return_value=role):
                login = self.client.post(
                    "/auth/login",
                    json={"email": f"{role}@example.com", "password": "Password123!"},
                )
            self.assertEqual(login.status_code, 200)
            self.assertEqual(login.json()["role"], role)

    def test_02_cannot_escalate_role_via_profile_update(self):
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        resp = self.client.put(
            "/auth/me",
            json={"full_name": "Hacker", "role": "doctor"},
        )
        self.assertEqual(resp.status_code, 422)

    def test_03_cross_role_endpoint_guards(self):
        # Caregiver cannot hit patient-only or doctor-only endpoints
        app.dependency_overrides[get_current_user] = lambda: _user("cg-1", "caregiver", "cg@example.com")
        self.assertEqual(self.client.get("/patient/caregivers").status_code, 403)
        self.assertEqual(self.client.get("/doctor/patients").status_code, 403)

        # Doctor cannot hit caregiver-only or patient-only endpoints
        app.dependency_overrides[get_current_user] = lambda: _user("doc-1", "doctor", "doc@example.com")
        self.assertEqual(self.client.get("/caregiver/patients").status_code, 403)
        self.assertEqual(self.client.get("/patient/doctors").status_code, 403)

        # Patient cannot hit caregiver or doctor endpoints
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        self.assertEqual(self.client.get("/caregiver/patients").status_code, 403)
        self.assertEqual(self.client.get("/doctor/patients").status_code, 403)

    def test_04_caregiver_consent_grant_access_and_revoke(self):
        # 1. Patient grants caregiver consent
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        sb_patient = MagicMock()
        sb_patient.rpc.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "cg-1", "full_name": "Caregiver One", "email": "cg@example.com", "role": "caregiver"}]
        )
        sb_patient.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])
        sb_patient.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(
            data=[{
                "id": "rel-cg-1",
                "patient_id": "pat-1",
                "caregiver_id": "cg-1",
                "relationship": "Son",
                "permission_status": "approved",
            }]
        )
        with patch("app.routers.patient.get_supabase", return_value=sb_patient):
            grant = self.client.post(
                "/patient/caregivers/consent",
                json={"caregiver_email": "cg@example.com", "relationship": "Son"},
            )
        self.assertEqual(grant.status_code, 201)
        self.assertEqual(grant.json()["relationship"]["permission_status"], "approved")

        # 2. Caregiver can access consented patient
        app.dependency_overrides[get_current_user] = lambda: _user("cg-1", "caregiver", "cg@example.com")
        sb_cg = MagicMock()
        sb_cg.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "rel-cg-1", "patient_id": "pat-1", "caregiver_id": "cg-1", "permission_status": "approved"}]
        )
        sb_cg.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "pat-1", "full_name": "Patient One"}]
        )
        sb_cg.table.return_value.select.return_value.eq.return_value.execute.return_value = SimpleNamespace(data=[])
        sb_cg.table.return_value.select.return_value.eq.return_value.order.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])

        with patch("app.routers.caregiver.get_supabase", return_value=sb_cg):
            ok_resp = self.client.get("/caregiver/patients/pat-1")
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(ok_resp.json()["profile"]["id"], "pat-1")

        # 3. After patient revokes consent, caregiver access is immediately blocked (403)
        sb_cg.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])
        with patch("app.routers.caregiver.get_supabase", return_value=sb_cg):
            blocked = self.client.get("/caregiver/patients/pat-1")
        self.assertEqual(blocked.status_code, 403)

    def test_05_doctor_consent_grant_access_and_revoke(self):
        # 1. Patient grants doctor consent
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        sb_patient = MagicMock()
        sb_patient.rpc.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "doc-1", "full_name": "Dr. Mehta", "email": "doc@example.com", "role": "doctor"}]
        )
        sb_patient.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])
        sb_patient.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "rel-doc-1", "patient_id": "pat-1", "doctor_id": "doc-1", "access_status": "approved"}]
        )
        with patch("app.routers.patient.get_supabase", return_value=sb_patient):
            grant = self.client.post("/patient/doctors/consent", json={"doctor_email": "doc@example.com"})
        self.assertEqual(grant.status_code, 201)

        # 2. Doctor can access consented patient records
        app.dependency_overrides[get_current_user] = lambda: _user("doc-1", "doctor", "doc@example.com")
        sb_doc = MagicMock()
        sb_doc.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "rel-doc-1", "patient_id": "pat-1", "doctor_id": "doc-1", "access_status": "approved"}]
        )
        sb_doc.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "pat-1", "full_name": "Patient One"}]
        )
        sb_doc.table.return_value.select.return_value.eq.return_value.execute.return_value = SimpleNamespace(data=[])
        sb_doc.table.return_value.select.return_value.eq.return_value.order.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])

        with patch("app.routers.doctor.get_supabase", return_value=sb_doc):
            ok_resp = self.client.get("/doctor/patients/pat-1/records")
        self.assertEqual(ok_resp.status_code, 200)

        # 3. Revoking consent immediately blocks doctor access (403)
        sb_doc.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(data=[])
        with patch("app.routers.doctor.get_supabase", return_value=sb_doc):
            blocked = self.client.get("/doctor/patients/pat-1/records")
        self.assertEqual(blocked.status_code, 403)

    def test_06_emergency_contacts_crud(self):
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient", "pat@example.com")
        sb = MagicMock()
        sb.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "ec-1", "patient_id": "pat-1", "contact_name": "Anita", "phone": "9998887776", "relationship": "Sister"}]
        )
        sb.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "ec-1", "patient_id": "pat-1", "contact_name": "Anita", "phone": "9998887776", "relationship": "Sister"}]
        )
        sb.table.return_value.delete.return_value.eq.return_value.eq.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": "ec-1"}]
        )
        with patch("app.routers.patient.get_supabase", return_value=sb):
            c = self.client.post("/patient/emergency-contacts", json={"contact_name": "Anita", "phone": "9998887776", "relationship": "Sister"})
            self.assertEqual(c.status_code, 201)
            lst = self.client.get("/patient/emergency-contacts")
            self.assertEqual(len(lst.json()["contacts"]), 1)
            d = self.client.delete("/patient/emergency-contacts/ec-1")
            self.assertEqual(d.status_code, 200)


if __name__ == "__main__":
    unittest.main()
