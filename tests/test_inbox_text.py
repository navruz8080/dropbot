import unittest

from services.inbox_text import bot_message, norm_lang, should_ping


class InboxTextTests(unittest.TestCase):
    def test_quiet_while_unread(self):
        self.assertFalse(should_ping(2, False))

    def test_ping_when_inbox_was_clear(self):
        self.assertTrue(should_ping(0, False))

    def test_ready_always_pings(self):
        self.assertTrue(should_ping(4, True))

    def test_ru_digest_plurals(self):
        self.assertIn("1 уведомление", bot_message("ru", 1))
        self.assertIn("2 уведомления", bot_message("ru", 2))
        self.assertIn("5 уведомлений", bot_message("ru", 5))
        self.assertIn("21 уведомление", bot_message("ru", 21))

    def test_ru_ready_plurals(self):
        self.assertEqual(bot_message("ru", 3, 1), "Ваша 1 посылка ждёт в ПВЗ.")
        self.assertEqual(bot_message("ru", 3, 3), "Ваши 3 посылки ждут в ПВЗ.")
        self.assertEqual(bot_message("ru", 3, 5), "Ваши 5 посылок ждут в ПВЗ.")

    def test_ready_wins_over_digest(self):
        text = bot_message("ru", 4, 2)
        self.assertNotIn("уведомлен", text)
        self.assertIn("ждут в ПВЗ", text)

    def test_tg_maps_to_tajik(self):
        self.assertEqual(norm_lang("tg"), "tj")
        self.assertIn("огоҳӣ", bot_message("tg", 1))


if __name__ == "__main__":
    unittest.main()
