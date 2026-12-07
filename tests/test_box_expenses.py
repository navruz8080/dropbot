import unittest
from decimal import Decimal

from services.box_expenses import ExpenseInputError, expense_view, rates_to_store


class BoxExpenseMathTests(unittest.TestCase):
    def test_places_and_kg_add_to_subtotal(self):
        view = expense_view(
            places=10,
            weight_kg="4.5",
            status="CLOSED",
            rate_per_place="1.5",
            rate_per_kg="2",
            internal_delivery="20",
            packaging="8.5",
        )
        self.assertEqual(view["places_sum"], 15.0)
        self.assertEqual(view["kg_sum"], 9.0)
        self.assertEqual(view["subtotal"], 52.5)
        self.assertEqual(view["total"], 52.5)
        self.assertIsNone(view["international_logistics"])
        self.assertFalse(view["international_open"])

    def test_half_up_on_place_and_kg(self):
        view = expense_view(
            places=3,
            weight_kg="1.005",
            status="IN_TRANSIT",
            rate_per_place="0.335",
            rate_per_kg="1",
        )
        self.assertEqual(view["places_sum"], 1.01)
        self.assertEqual(view["kg_sum"], 1.01)

    def test_international_joins_total_only_when_set(self):
        view = expense_view(
            places=1,
            weight_kg=1,
            status="AT_PVZ",
            rate_per_place=2,
            internal_delivery=3,
            international_logistics="40.5",
        )
        self.assertEqual(view["subtotal"], 5.0)
        self.assertEqual(view["total"], 45.5)
        self.assertTrue(view["international_open"])


class BoxExpenseRulesTests(unittest.TestCase):
    def test_open_box_is_rejected(self):
        with self.assertRaises(ExpenseInputError):
            rates_to_store({"rate_per_place": 1}, status="OPEN", previous_international=None)

    def test_international_waits_for_pvz(self):
        with self.assertRaises(ExpenseInputError) as caught:
            rates_to_store(
                {"international_logistics": 100},
                status="CLOSED",
                previous_international=None,
            )
        self.assertIn("ПВЗ", str(caught.exception))

    def test_closed_box_keeps_previous_international(self):
        stored = rates_to_store(
            {"rate_per_kg": "3.25", "packaging": 12},
            status="IN_TRANSIT",
            previous_international=80,
        )
        self.assertEqual(stored["rate_per_kg"], Decimal("3.2500"))
        self.assertEqual(stored["international_logistics"], 80)

    def test_pvz_accepts_international(self):
        stored = rates_to_store(
            {"international_logistics": "15.5"},
            status="AT_PVZ",
            previous_international=None,
        )
        self.assertEqual(str(stored["international_logistics"]), "15.50")

    def test_pvz_can_clear_international(self):
        stored = rates_to_store(
            {"international_logistics": None},
            status="AT_PVZ",
            previous_international=40,
        )
        self.assertIsNone(stored["international_logistics"])

    def test_negative_is_rejected(self):
        with self.assertRaises(ExpenseInputError):
            rates_to_store({"internal_delivery": -1}, status="CLOSED", previous_international=None)
