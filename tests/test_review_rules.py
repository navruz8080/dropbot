import unittest

from services.review_rules import (
    COMMENT_LIMIT,
    TextTooLong,
    clean_text,
    is_low,
    low_review_alert,
    publish_now,
    pvz_label,
    review_state,
    short_name,
    summarize,
)


class NameTests(unittest.TestCase):
    def test_second_word_becomes_an_initial(self):
        self.assertEqual(short_name("Ярашева Зарафшон"), "Ярашева З.")
        self.assertEqual(short_name("  Алишер   Каримов  Саидович "), "Алишер К.")

    def test_single_word_and_empty(self):
        self.assertEqual(short_name("Фарход"), "Фарход")
        self.assertEqual(short_name(""), "")
        self.assertEqual(short_name(None), "")

    def test_pvz_label_drops_service_notes(self):
        self.assertEqual(pvz_label("19-й микрорайон Худжанд (архив)"), "19-й микрорайон Худжанд")
        self.assertEqual(pvz_label(" Истаравшан "), "Истаравшан")
        self.assertEqual(pvz_label(None), "")


class PublishTests(unittest.TestCase):
    def test_low_rating_starts_at_three(self):
        self.assertTrue(is_low(1))
        self.assertTrue(is_low(3))
        self.assertFalse(is_low(4))
        self.assertFalse(is_low(5))

    def test_only_low_rating_with_text_waits_for_check(self):
        self.assertTrue(publish_now(5, "Всё отлично"))
        self.assertTrue(publish_now(4, None))
        self.assertTrue(publish_now(2, None))
        self.assertTrue(publish_now(2, "   "))
        self.assertFalse(publish_now(2, "Долго ждал"))
        self.assertFalse(publish_now(3, "Так себе"))

    def test_state_names(self):
        self.assertEqual(review_state(True, False), "published")
        self.assertEqual(review_state(False, False), "pending")
        self.assertEqual(review_state(False, True), "hidden")
        self.assertEqual(review_state(True, True), "hidden")
        self.assertEqual(review_state(None, None), "pending")


class TextTests(unittest.TestCase):
    def test_text_is_trimmed_and_empty_becomes_none(self):
        self.assertEqual(clean_text("  Спасибо \n"), "Спасибо")
        self.assertIsNone(clean_text("   "))
        self.assertIsNone(clean_text(None))

    def test_long_text_is_refused_not_cut(self):
        self.assertEqual(len(clean_text("а" * COMMENT_LIMIT)), COMMENT_LIMIT)
        with self.assertRaises(TextTooLong):
            clean_text("а" * (COMMENT_LIMIT + 1))


class SummaryTests(unittest.TestCase):
    def test_average_and_bars(self):
        result = summarize({5: 13, 2: 1})
        self.assertEqual(result["count"], 14)
        self.assertEqual(result["average"], 4.8)
        self.assertEqual([bar["stars"] for bar in result["bars"]], [5, 4, 3, 2, 1])
        self.assertEqual(result["bars"][0], {"stars": 5, "count": 13, "share": 0.929})
        self.assertEqual(result["bars"][1], {"stars": 4, "count": 0, "share": 0.0})

    def test_empty_summary_has_no_average(self):
        result = summarize({})
        self.assertEqual(result["count"], 0)
        self.assertIsNone(result["average"])
        self.assertEqual(len(result["bars"]), 5)

    def test_garbage_ratings_are_ignored(self):
        result = summarize({5: 2, 0: 9, 7: 3, None: 1})
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["average"], 5.0)


class AlertTests(unittest.TestCase):
    def test_alert_names_the_client_and_quotes_the_text(self):
        text = low_review_alert(2, "Долго ждал", "Ярашева Зарафшон", "KH1 WKBXR", "Истаравшан")
        self.assertIn("Оценка 2 из 5", text)
        self.assertIn("Ярашева Зарафшон, KH1 WKBXR, Истаравшан", text)
        self.assertIn("«Долго ждал»", text)
        self.assertIn("после проверки", text)

    def test_alert_without_text_says_so(self):
        text = low_review_alert(1, None, "", "", "")
        self.assertIn("Оценка 1 из 5", text)
        self.assertIn("Без текста", text)
        self.assertNotIn("после проверки", text)
        self.assertNotIn(", ,", text)


if __name__ == "__main__":
    unittest.main()
