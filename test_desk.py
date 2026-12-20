import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "skills" / "santa-desk"))
from desk import run


class Demo(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.addCleanup(self.db.close)
        run(self.db, "init")

    def proposal(self):
        return run(self.db, "propose", "DEMO-001", "SANTA-100", "SAT-1615")

    def status(self):
        return run(self.db, "status", "SANTA-100")

    def test_proposal_does_not_move_or_confirm(self):
        before = self.status()
        p = self.proposal()
        self.assertTrue(p["approval_required"])
        self.assertEqual(self.proposal()["id"], p["id"])
        self.assertEqual(self.status(), before)

    def test_move_keeps_credit_payment_and_booking_and_replay_is_safe(self):
        before = self.status()
        pid = self.proposal()["id"]
        self.assertEqual(run(self.db, "apply", pid)["status"], "moved")
        self.assertEqual(run(self.db, "apply", pid)["status"], "already_applied")
        self.assertEqual(self.status(), before | {"greeting": before["greeting"] | {"theme":"Christmas Greetings","state":"queued"},"slot": "SAT-1615", "revision": 2,
                         "time": "Sat Dec 19, 4:15 p.m. ET", "simulated_confirmations": 1})

    def test_full_slot_rejected(self):
        before = self.status()
        with self.assertRaisesRegex(ValueError, "unavailable"):
            run(self.db, "propose", "DIFFERENT", "SANTA-100", "SAT-1600")
        self.assertEqual(self.status(), before)

    def test_capacity_rechecked_on_apply(self):
        before = self.status()
        pid = self.proposal()["id"]
        with self.db:
            self.db.execute("UPDATE slot SET capacity=0 WHERE id='SAT-1615'")
        with self.assertRaisesRegex(ValueError, "unavailable"):
            run(self.db, "apply", pid)
        self.assertEqual(self.status(), before)

    def test_stale_booking_rejected(self):
        pid = self.proposal()["id"]
        with self.db:
            self.db.execute("UPDATE booking SET revision=2 WHERE id='SANTA-100'")
        before = self.status()
        with self.assertRaisesRegex(ValueError, "fresh approval"):
            run(self.db, "apply", pid)
        self.assertEqual(self.status(), before)

    def test_unknown_approval_rejected(self):
        before = self.status()
        with self.assertRaisesRegex(ValueError, "Unknown proposal"):
            run(self.db, "apply", "SD-not-real")
        self.assertEqual(self.status(), before)

    def test_request_id_conflict_rejected(self):
        self.proposal()
        with self.assertRaisesRegex(ValueError, "different details"):
            run(self.db, "propose", "DEMO-001", "SANTA-100", "SAT-1600")
