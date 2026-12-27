"""Phase 3 tests: Scheduler, Web Push, missed-dose detection, caregiver alerts, and notification APIs."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.security import AuthenticatedUser, get_current_user
from app.main import app
from app.services.push_service import deliver_push_to_user
from app.services.scheduler_service import run_scheduler_cycle


def _user(uid: str, role: str = "patient") -> AuthenticatedUser:
    return AuthenticatedUser(id=uid, access_token=f"tok-{uid}", email=f"{uid}@example.com", role=role)  # type: ignore[arg-type]


class _InMemoryDB:
    """Lightweight in-memory Supabase-like table simulator for deterministic scheduler & idempotency tests."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {
            "medicine_reminders": [],
            "medication_dose_logs": [],
            "notifications": [],
            "notification_preferences": [],
            "push_subscriptions": [],
            "caregiver_relationships": [],
            "profiles": [],
        }
        self._seq = 0

    def table(self, name: str):
        return _TableQuery(self, name)

    def next_id(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}-{self._seq}"


class _TableQuery:
    def __init__(self, db: _InMemoryDB, table_name: str) -> None:
        self.db = db
        self.table_name = table_name
        self._op = "select"
        self._payload = None
        self._filters: list[tuple[str, str, object]] = []
        self._limit: int | None = None

    def select(self, *_args):
        self._op = "select"
        return self

    def insert(self, payload):
        self._op = "insert"
        self._payload = payload
        return self

    def update(self, payload):
        self._op = "update"
        self._payload = payload
        return self

    def delete(self):
        self._op = "delete"
        return self

    def eq(self, col, val):
        self._filters.append(("eq", col, val))
        return self

    def neq(self, col, val):
        self._filters.append(("neq", col, val))
        return self

    def lte(self, col, val):
        self._filters.append(("lte", col, val))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, n: int):
        self._limit = n
        return self

    def _matches(self, row: dict) -> bool:
        for op, col, val in self._filters:
            rv = row.get(col)
            if op == "eq" and rv != val:
                return False
            if op == "neq" and rv == val:
                return False
            if op == "lte" and (rv is None or str(rv) > str(val)):
                return False
        return True

    def execute(self):
        rows = self.db.tables[self.table_name]
        if self._op == "select":
            matched = [dict(r) for r in rows if self._matches(r)]
            if self._limit is not None:
                matched = matched[: self._limit]
            return SimpleNamespace(data=matched)

        if self._op == "insert":
            item = dict(self._payload)
            item.setdefault("id", self.db.next_id(self.table_name[:3]))
            item.setdefault("created_at", datetime.now(timezone.utc).isoformat())
            rows.append(item)
            return SimpleNamespace(data=[dict(item)])

        if self._op == "update":
            updated = []
            for r in rows:
                if self._matches(r):
                    r.update(self._payload)
                    updated.append(dict(r))
            return SimpleNamespace(data=updated)

        if self._op == "delete":
            kept = []
            deleted = []
            for r in rows:
                if self._matches(r):
                    deleted.append(dict(r))
                else:
                    kept.append(r)
            self.db.tables[self.table_name] = kept
            return SimpleNamespace(data=deleted)

        return SimpleNamespace(data=[])


class TestPhase3NotificationsAndScheduler(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_01_push_subscription_multi_device_and_expired_cleanup(self):
        db = _InMemoryDB()
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient")

        with patch("app.services.notification_service.get_supabase", return_value=db):
            r1 = self.client.post(
                "/notifications/subscribe",
                json={"endpoint": "https://push.example.com/dev1", "keys": {"p256dh": "k1" * 10, "auth": "a1" * 6}},
            )
            r2 = self.client.post(
                "/notifications/subscribe",
                json={"endpoint": "https://push.example.com/dev2", "keys": {"p256dh": "k2" * 10, "auth": "a2" * 6}},
            )
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(len(db.tables["push_subscriptions"]), 2)

        # Simulate dev1 succeeding (201) and dev2 returning 410 Gone -> dev2 deactivated
        with patch("app.services.push_service.is_vapid_configured", return_value=True), \
             patch("app.services.push_service.send_web_push", side_effect=[(True, 201), (False, 410)]):
            sent, failed = deliver_push_to_user(db, "pat-1", "Test", "Body")
        self.assertEqual(sent, 1)
        self.assertEqual(failed, 1)
        self.assertFalse(db.tables["push_subscriptions"][1]["is_active"])

    def test_02_scheduler_creates_dose_reminder_and_is_idempotent(self):
        db = _InMemoryDB()
        # Reminder scheduled for 08:00 Asia/Kolkata (= 02:30 UTC)
        db.tables["medicine_reminders"].append({
            "id": "rem-1",
            "patient_id": "pat-1",
            "medicine_name": "Dolo 650",
            "instructions": "After food",
            "scheduled_times": ["08:00"],
            "start_date": "2026-12-27",
            "end_date": None,
            "timezone": "Asia/Kolkata",
            "status": "active",
        })

        now_due = datetime(2026, 12, 27, 2, 35, 0, tzinfo=timezone.utc)
        with patch("app.services.notification_service.deliver_push_to_user", return_value=(1, 0)):
            s1 = run_scheduler_cycle(supabase_admin=db, now_utc=now_due, grace_minutes=30)
            # Run a second time (duplicate execution / restart)
            s2 = run_scheduler_cycle(supabase_admin=db, now_utc=now_due, grace_minutes=30)

        self.assertEqual(s1["dose_logs_created"], 1)
        self.assertEqual(s1["reminder_notifications_created"], 1)
        self.assertEqual(s2["dose_logs_created"], 0)
        self.assertEqual(s2["reminder_notifications_created"], 0)
        self.assertEqual(len(db.tables["medication_dose_logs"]), 1)
        self.assertEqual(len(db.tables["notifications"]), 1)

    def test_03_missed_dose_detection_and_caregiver_consent_rules(self):
        db = _InMemoryDB()
        db.tables["profiles"].append({"id": "pat-1", "full_name": "Ramesh Patel", "email": "pat@example.com"})
        db.tables["medicine_reminders"].append({
            "id": "rem-1",
            "patient_id": "pat-1",
            "medicine_name": "Metformin",
            "scheduled_times": ["08:00"],
            "start_date": "2026-12-27",
            "end_date": None,
            "timezone": "Asia/Kolkata",
            "status": "active",
        })
        # Approved caregiver + Revoked caregiver + Unrelated caregiver
        db.tables["caregiver_relationships"].extend([
            {"id": "rel-1", "patient_id": "pat-1", "caregiver_id": "cg-approved", "permission_status": "approved", "receive_missed_dose_alerts": True},
            {"id": "rel-2", "patient_id": "pat-1", "caregiver_id": "cg-revoked", "permission_status": "revoked", "receive_missed_dose_alerts": True},
        ])
        # Pending dose at 02:30 UTC
        db.tables["medication_dose_logs"].append({
            "id": "log-pending",
            "reminder_id": "rem-1",
            "patient_id": "pat-1",
            "medicine_name_snapshot": "Metformin",
            "scheduled_at": "2026-12-27T02:30:00+00:00",
            "status": "pending",
        })
        # Taken dose at 02:30 UTC on another reminder must NEVER become missed
        db.tables["medication_dose_logs"].append({
            "id": "log-taken",
            "reminder_id": "rem-1",
            "patient_id": "pat-1",
            "medicine_name_snapshot": "Metformin",
            "scheduled_at": "2026-12-26T02:30:00+00:00",
            "status": "taken",
        })

        # 35 minutes later (past 30-min grace period)
        now_missed = datetime(2026, 12, 27, 3, 5, 0, tzinfo=timezone.utc)
        with patch("app.services.notification_service.deliver_push_to_user", return_value=(1, 0)):
            stats = run_scheduler_cycle(supabase_admin=db, now_utc=now_missed, grace_minutes=30)

        self.assertEqual(stats["doses_marked_missed"], 1)
        self.assertEqual(stats["patient_missed_notifications"], 1)
        self.assertEqual(stats["caregiver_missed_alerts"], 1)

        # Verify taken dose stayed taken
        self.assertEqual(db.tables["medication_dose_logs"][1]["status"], "taken")
        # Verify missed_detected_at was set and no doubling instruction was given
        self.assertIsNotNone(db.tables["medication_dose_logs"][0]["missed_detected_at"])

        notified_users = {n["user_id"] for n in db.tables["notifications"]}
        self.assertIn("pat-1", notified_users)
        self.assertIn("cg-approved", notified_users)
        self.assertNotIn("cg-revoked", notified_users)

        pat_msg = next(n["message"] for n in db.tables["notifications"] if n["user_id"] == "pat-1")
        self.assertIn("Do not double", pat_msg)

    def test_04_notification_management_endpoints_and_scheduler_auth(self):
        db = _InMemoryDB()
        db.tables["notifications"].append({
            "id": "n-1",
            "user_id": "pat-1",
            "notification_type": "medicine_reminder",
            "title": "Medicine Reminder",
            "message": "Time for Dolo 650",
            "action_url": "/patient/reminders",
            "status": "sent",
        })
        app.dependency_overrides[get_current_user] = lambda: _user("pat-1", "patient")

        with patch("app.services.notification_service.get_supabase", return_value=db):
            lst = self.client.get("/notifications")
            self.assertEqual(lst.status_code, 200)
            self.assertEqual(lst.json()["unread_count"], 1)

            read_one = self.client.patch("/notifications/n-1/read")
            self.assertEqual(read_one.status_code, 200)
            self.assertEqual(read_one.json()["notification"]["status"], "read")

            prefs = self.client.put("/notifications/preferences", json={"missed_dose_alerts_enabled": False})
            self.assertEqual(prefs.status_code, 200)
            self.assertFalse(prefs.json()["missed_dose_alerts_enabled"])

            dismiss = self.client.delete("/notifications/n-1")
            self.assertEqual(dismiss.status_code, 200)

        # Scheduler endpoint security
        with patch("app.routers.scheduler.SCHEDULER_SECRET", "top-secret-123"):
            bad = self.client.post("/scheduler/run", headers={"X-Scheduler-Secret": "wrong"})
            self.assertEqual(bad.status_code, 401)
            with patch("app.routers.scheduler.run_scheduler_cycle", return_value={"doses_marked_missed": 0}):
                good = self.client.post("/scheduler/run", headers={"X-Scheduler-Secret": "top-secret-123"})
            self.assertEqual(good.status_code, 200)


if __name__ == "__main__":
    unittest.main()
