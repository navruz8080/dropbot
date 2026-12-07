import unittest
from datetime import datetime

from services.track_facts import accepted_moment, merge_track


class TrackFactsTests(unittest.TestCase):
    def test_history_wins_over_later_update(self):
        warehouse = datetime(2026, 10, 2, 9, 0)
        later = datetime(2026, 10, 14, 18, 0)
        self.assertEqual(accepted_moment("AT_PVZ", warehouse, later), warehouse)

    def test_still_at_warehouse_uses_updated_at(self):
        updated = datetime(2026, 10, 12, 11, 30)
        self.assertEqual(accepted_moment("IU_STOCK", None, updated), updated)
        self.assertEqual(accepted_moment("in_stock", None, updated), updated)

    def test_moved_on_without_history_has_no_warehouse_date(self):
        self.assertIsNone(accepted_moment("AT_PVZ", None, datetime(2026, 10, 14)))
        self.assertIsNone(accepted_moment("AWAITING_IU", None, datetime(2026, 10, 1)))

    def test_merge_keeps_track_and_fills_name(self):
        merged = merge_track(
            {"id": 7, "track": "YT1"},
            {
                "track": "YT1",
                "name": "Держатель",
                "label": "Держатель",
                "status": "IU_STOCK",
                "weight": 1.2,
                "pvz": "",
                "accepted_at": "2026-10-12T11:30:00",
            },
        )
        self.assertEqual(merged["name"], "Держатель")
        self.assertEqual(merged["track"], "YT1")
        self.assertEqual(merged["weight"], 1.2)
        self.assertNotIn("pvz", merged)
        self.assertEqual(merged["accepted_at"], "2026-10-12T11:30:00")

    def test_merge_without_facts_leaves_payload(self):
        raw = {"id": 7, "track": "YT1"}
        self.assertEqual(merge_track(raw, None), raw)
        self.assertEqual(raw, {"id": 7, "track": "YT1"})
