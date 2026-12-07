import unittest
from unittest import mock

from services import review_widget
from services.parcel_widget import PILOT_USER_IDS, UNREACHABLE
from services.parcel_widget_html import html_fits, packed_size
from services.parcel_widget_text import review_headline, review_phrase
from services.review_widget import NOT_PILOT, review_request, wants_review_card
from services.review_widget_html import review_html

URL = "https://t.me/cargo365plus_bot?startapp=review"
PILOT = sorted(PILOT_USER_IDS)[0]


class ReviewTextTests(unittest.TestCase):
    def test_russian_sentence_thanks_and_asks(self):
        self.assertEqual(
            review_headline(5),
            "Ваши 5 посылок получены. Спасибо, что выбрали Drop! Как прошла выдача?",
        )
        self.assertEqual(
            review_headline(1),
            "Ваша 1 посылка получена. Спасибо, что выбрали Drop! Как прошла выдача?",
        )

    def test_card_phrase_follows_russian_plural(self):
        self.assertEqual(review_phrase(1), "посылка получена")
        self.assertEqual(review_phrase(3), "посылки получены")
        self.assertEqual(review_phrase(5), "посылок получено")
        self.assertEqual(review_phrase(21), "посылка получена")

    def test_tajik_and_uzbek_use_app_question(self):
        self.assertEqual(review_headline(2, "tj"), "Шумо 2 бастаро гирифтед. Ташаккур! Супоридан чӣ гуна буд?")
        self.assertEqual(review_headline(1, "tj"), "Шумо бастаро гирифтед. Ташаккур! Супоридан чӣ гуна буд?")
        self.assertEqual(review_headline(2, "uz"), "2 та посылкани олиб кетдингиз. Раҳмат! Бериш қандай ўтди?")
        self.assertEqual(review_headline(1, "uz"), "Посылкани олиб кетдингиз. Раҳмат! Бериш қандай ўтди?")

    def test_unknown_language_reads_russian(self):
        self.assertEqual(review_headline(5, "en"), review_headline(5))
        self.assertEqual(review_headline(5, "tg"), review_headline(5, "tj"))


class ReviewHtmlTests(unittest.TestCase):
    def test_card_fits_the_telegram_limit(self):
        for lang in ("ru", "tj", "uz"):
            for count in (1, 5, 137):
                html = review_html(count, URL, lang)
                self.assertTrue(html_fits(html), f"{lang} {count}: {packed_size(html)}")
                self.assertLess(packed_size(html), 3800, lang)

    def test_card_asks_for_stars_and_opens_review_form(self):
        html = review_html(5, URL)
        self.assertIn('<b id="n">5</b>', html)
        self.assertIn("посылок получено", html)
        self.assertIn("Как прошла выдача?", html)
        self.assertIn(">Оценить</button>", html)
        self.assertEqual(html.count("<i><svg"), 5)
        self.assertIn("openTelegramLink('https://t.me/cargo365plus_bot?startapp=review'+(R||''))", html)

    def test_card_has_no_track_list_and_no_leftover_tokens(self):
        html = review_html(5, URL)
        self.assertNotIn("data-t=", html)
        self.assertNotIn("querySelectorAll", html)
        for token in ("@A", "@R", "@N", "@U", "@C"):
            self.assertNotIn(token, html)

    def test_only_system_fonts_and_no_network(self):
        html = review_html(2, URL)
        for banned in ("Onest", "@font-face", "http://", "text-shadow", "fetch(", "XMLHttpRequest"):
            self.assertNotIn(banned, html)

    def test_translated_card_has_no_russian_ui(self):
        for lang, button in (("tj", "Баҳо диҳед"), ("uz", "Баҳолаш")):
            html = review_html(12, URL, lang)
            self.assertIn(f">{button}</button>", html)
            for russian in ("Оценить", "посыл" if lang == "tj" else "получен", "Спасибо", "Как прошла"):
                self.assertNotIn(russian, html, lang)

    def test_zero_count_still_draws_one(self):
        html = review_html(0, URL)
        self.assertIn('<b id="n">1</b>', html)
        self.assertIn("посылка получена", html)


class ReviewRequestTests(unittest.TestCase):
    def test_request_carries_card_and_caption(self):
        body = review_request(PILOT, 3, "ru", with_caption=True)
        self.assertEqual(body["chat_id"], PILOT)
        self.assertEqual(body["caption"], review_headline(3))
        self.assertIn("startapp=review", body["html"])

    def test_caption_can_be_switched_off(self):
        self.assertNotIn("caption", review_request(PILOT, 3, "ru", with_caption=False))

    def test_any_client_gets_the_card(self):
        self.assertTrue(wants_review_card(PILOT))
        self.assertTrue(wants_review_card(999000111))
        self.assertFalse(wants_review_card(None))
        self.assertFalse(wants_review_card(0))


class ReviewNoticeTests(unittest.IsolatedAsyncioTestCase):
    async def _run(self, chat_id, widget_result, text_result=True, lang="ru"):
        texts, posted = [], []

        async def fake_text(chat, text, reply_markup=None):
            texts.append((chat, text, reply_markup))
            return text_result

        async def fake_post(body):
            posted.append(body)
            return widget_result

        async def fake_lang(chat):
            return lang

        with (
            mock.patch.object(review_widget, "post_widget_body", fake_post),
            mock.patch.object(review_widget, "chat_language", fake_lang),
            mock.patch("services.tg_http.tg_send_message", fake_text),
            mock.patch("builtins.print"),
        ):
            result = await review_widget.send_review_notice(chat_id, 2)
        return result, posted, texts

    async def test_any_client_gets_the_card_in_their_language(self):
        result, posted, texts = await self._run(999000111, (True, ""), lang="uz")
        self.assertEqual(result, (True, "widget"))
        self.assertEqual(len(posted), 1)
        self.assertIn("Баҳолаш", posted[0]["html"])
        self.assertEqual(texts, [])

    async def test_failed_card_falls_back_to_text_with_a_button(self):
        result, _posted, texts = await self._run(PILOT, (False, "Bad Request: WIDGET_HTML_INVALID"))
        self.assertEqual(result, (True, "text"))
        chat, text, markup = texts[0]
        self.assertEqual((chat, text), (PILOT, review_headline(2)))
        button = markup["inline_keyboard"][0][0]
        self.assertEqual(button["text"], "Оценить")
        self.assertTrue(button["url"].endswith("startapp=review"))

    async def test_blocked_user_gets_no_second_attempt(self):
        result, _posted, texts = await self._run(PILOT, (False, "Forbidden: bot was blocked by the user"))
        self.assertEqual(result, (False, UNREACHABLE))
        self.assertEqual(texts, [])

    async def test_invalid_chat_is_skipped(self):
        result, posted, texts = await self._run(0, (True, ""))
        self.assertEqual(result, (False, NOT_PILOT))
        self.assertEqual((posted, texts), ([], []))


if __name__ == "__main__":
    unittest.main()
