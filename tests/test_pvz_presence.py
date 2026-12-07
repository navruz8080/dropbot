"""Статус двери считается без базы: таймер открывает, «закрыто» само не открывается."""
import unittest
from datetime import datetime, timedelta, timezone

from services.pvz_presence import effective_presence, plan_presence

NOW = datetime(2026, 10, 5, 9, 0, tzinfo=timezone.utc)


class DoorPresenceTests(unittest.TestCase):
    def test_expired_away_reads_as_open(self):
        status, until = effective_presence("away", NOW - timedelta(minutes=1), NOW)
        self.assertEqual(status, "open")
        self.assertIsNone(until)

    def test_lunch_still_running(self):
        end = NOW + timedelta(minutes=20)
        status, until = effective_presence("lunch", end, NOW)
        self.assertEqual(status, "lunch")
        self.assertEqual(until, end)

    def test_closed_does_not_expire(self):
        status, until = effective_presence("closed", NOW - timedelta(hours=5), NOW)
        self.assertEqual(status, "closed")
        self.assertIsNone(until)

    def test_naive_until_is_treated_as_utc(self):
        end = datetime(2026, 10, 5, 9, 30)
        status, until = effective_presence("away", end, NOW)
        self.assertEqual(status, "away")
        self.assertEqual(until, end.replace(tzinfo=timezone.utc))

    def test_lunch_defaults_to_one_hour(self):
        status, until = plan_presence("lunch", None, NOW)
        self.assertEqual(status, "lunch")
        self.assertEqual(until, NOW + timedelta(minutes=60))

    def test_away_requires_a_chip(self):
        with self.assertRaises(ValueError):
            plan_presence("away", None, NOW)

    def test_open_clears_timer(self):
        status, until = plan_presence("open", 30, NOW)
        self.assertEqual(status, "open")
        self.assertIsNone(until)

    def test_unknown_status(self):
        with self.assertRaises(ValueError):
            plan_presence("break", 15, NOW)


if __name__ == "__main__":
    unittest.main()
