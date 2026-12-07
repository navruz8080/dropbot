"""Месяцы выданных килограммов: пропуски заполняются, новые сверху."""
import unittest

from services.admin_reports import fill_issued_months


class IssuedMonthTests(unittest.TestCase):
    def test_fills_gaps_and_puts_newest_first(self):
        rows = [("2026-08", 10.04), ("2026-10", 2)]
        months = fill_issued_months(rows, "2026-10")
        self.assertEqual(
            [(m["month"], m["kg"]) for m in months],
            [("2026-10", 2.0), ("2026-09", 0.0), ("2026-08", 10.0)],
        )

    def test_current_month_exists_when_nothing_issued(self):
        months = fill_issued_months([], "2026-10")
        self.assertEqual(months, [{"month": "2026-10", "kg": 0.0}])

    def test_ignores_bad_month_keys(self):
        months = fill_issued_months([("nope", 5), ("2026-13", 4)], "2026-10")
        self.assertEqual(months, [{"month": "2026-10", "kg": 0.0}])


if __name__ == "__main__":
    unittest.main()
