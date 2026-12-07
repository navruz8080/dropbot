"""Правила срока бонусов и списания по лотам."""
import unittest
from datetime import datetime, timedelta, timezone

from services.bonus_rules import (
    EXPIRE_AFTER,
    KG_TO_SOMONI,
    REMIND_AFTER,
    needs_expire,
    needs_remind,
    somoni_of,
    take_from_lots,
)


class BonusRulesTests(unittest.TestCase):
    def test_course_is_thirty(self):
        self.assertEqual(KG_TO_SOMONI, 30)
        self.assertEqual(somoni_of(0.5), 15)
        self.assertEqual(somoni_of(1), 30)

    def test_remind_after_three_weeks_once(self):
        start = datetime(2026, 11, 11, tzinfo=timezone.utc)
        self.assertFalse(needs_remind(start, None, start + REMIND_AFTER - timedelta(seconds=1)))
        self.assertTrue(needs_remind(start, None, start + REMIND_AFTER))
        self.assertFalse(needs_remind(start, start + REMIND_AFTER, start + REMIND_AFTER + timedelta(days=1)))

    def test_expire_after_two_months(self):
        start = datetime(2026, 11, 11, tzinfo=timezone.utc)
        self.assertFalse(needs_expire(start, 1.2, start + EXPIRE_AFTER - timedelta(seconds=1)))
        self.assertTrue(needs_expire(start, 1.2, start + EXPIRE_AFTER))
        self.assertFalse(needs_expire(start, 0, start + EXPIRE_AFTER))

    def test_fifo_debit(self):
        lots = [
            {"id": 1, "remaining_kg": 0.4},
            {"id": 2, "remaining_kg": 1.0},
        ]
        next_lots, taken = take_from_lots(lots, 0.7)
        self.assertEqual(taken, 0.7)
        self.assertEqual(next_lots[0]["remaining_kg"], 0.0)
        self.assertEqual(next_lots[1]["remaining_kg"], 0.7)
        self.assertEqual(lots[0]["remaining_kg"], 0.4)


if __name__ == "__main__":
    unittest.main()
