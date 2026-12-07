import unittest
from datetime import datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from services.shipment_report import (
    ShipmentInputError,
    build_report_xlsx,
    check_boxes,
    normalize_shipment,
    present,
)


def _sample(shipment_id, places, codes, local=None):
    return {
        "id": shipment_id,
        "created_at": datetime(2026, 11, 4, 12, 0),
        "places": places,
        "rate_per_place": "2.5",
        "weight_kg": "10",
        "rate_per_kg": "1",
        "internal_delivery": "4",
        "local_cost": local,
        "boxes": [{"box_code": code} for code in codes],
        "extras": [{"title": "Скотч", "amount": "1.5"}],
    }


class ShipmentInputTests(unittest.TestCase):
    def test_places_are_typed_not_taken_from_packages(self):
        stored = normalize_shipment({
            "box_ids": [3, 3, 8],
            "places": "6",
            "rate_per_place": "2",
            "weight_kg": "12.5",
            "rate_per_kg": "3",
            "internal_delivery": "10",
            "extras": [{"title": "Мешок", "amount": "4"}],
        })
        self.assertEqual(stored["places"], 6)
        self.assertEqual(stored["box_ids"], [3, 8])
        self.assertEqual(stored["extras"][0]["amount"], Decimal("4.00"))
        self.assertIsNone(stored["local_cost"])

    def test_open_box_and_second_shipment_are_rejected(self):
        found = [
            {"id": 1, "box_code": "KH-1", "status": "OPEN"},
            {"id": 2, "box_code": "SP-2", "status": "CLOSED"},
        ]
        with self.assertRaises(ShipmentInputError):
            check_boxes(found, [1], set())
        with self.assertRaises(ShipmentInputError) as caught:
            check_boxes(found, [2], {2})
        self.assertIn("SP-2", str(caught.exception))

    def test_total_uses_typed_places_and_waits_for_tajikistan(self):
        view = present(_sample(1, 4, ["KH-1", "SP-9"]))
        self.assertEqual(view["places_sum"], 10.0)
        self.assertEqual(view["kg_sum"], 10.0)
        self.assertEqual(view["before_local"], 25.5)
        self.assertTrue(view["local_pending"])
        self.assertEqual(view["total"], 25.5)


class ShipmentExcelTests(unittest.TestCase):
    def test_shipments_are_stacked_in_one_sheet(self):
        blob = build_report_xlsx([
            _sample(1, 4, ["KH-1", "SP-9"]),
            _sample(2, 2, ["KH-20"], local="100"),
        ])
        sheet = load_workbook(BytesIO(blob)).active
        texts = []
        for row in sheet.iter_rows(min_col=1, max_col=1, values_only=True):
            if row[0]:
                texts.append(str(row[0]))
        first = texts.index("Поставка 1 · 04.11.2026")
        second = texts.index("Поставка 2 · 04.11.2026")
        self.assertLess(first, second)
        flat = [cell for row in sheet.iter_rows(values_only=True) for cell in row]
        self.assertIn("KH-1, SP-9", flat)
        self.assertEqual(texts.count("Итого"), 2)
        self.assertIn("Всего по отчёту", texts)
