import unittest
from types import SimpleNamespace
from unittest import mock

from services import parcel_widget
from services.parcel_widget import UNREACHABLE, build_card, is_unreachable, widget_request
from services.parcel_widget_html import (
    AT_PVZ,
    IU,
    MAX_TRACK_ROWS,
    READY,
    SORTING_HINT,
    TRANSIT,
    clean_name,
    clean_track,
    html_fits,
    package_word,
    packed_size,
    status_headline,
    theme_status,
    widget_html,
)

STATUSES = (IU, TRANSIT, AT_PVZ, READY)
PVZ = "Спитаменский район"
LONG_PVZ = "19-й микрорайон Худжанд (архив)"
TRACKS = ["YT1082456712301", "SF5144017902450", "JT5533890108332", "YT4", "YT5"]
NAMED_TRACKS = [
    {"track": "YT1082456712301", "name": "Наушники"},
    {"track": "SF5144017902450", "custom_label": "Кроссовки"},
    {"track": "JT5533890108332", "description": "Чехол для телефона"},
    {"track": "YT4"},
    {"track": "YT5", "name": "Часы"},
]


class HeadlineTests(unittest.TestCase):
    def test_word_follows_russian_plural(self):
        self.assertEqual(package_word(1), "посылка")
        self.assertEqual(package_word(3), "посылки")
        self.assertEqual(package_word(5), "посылок")
        self.assertEqual(package_word(11), "посылок")
        self.assertEqual(package_word(21), "посылка")
        self.assertEqual(package_word(112), "посылок")

    def test_each_status_has_its_sentence(self):
        self.assertEqual(
            status_headline(IU, 5, PVZ),
            "Ваши 5 посылок приняты на нашем складе в Китае",
        )
        self.assertEqual(
            status_headline(TRANSIT, 5, PVZ),
            "Ваши 5 посылок покинули Китай и едут к вам",
        )
        self.assertEqual(
            status_headline(AT_PVZ, 5, PVZ),
            f"Ваши 5 посылок прибыли в {PVZ}, мы их сортируем. {SORTING_HINT}.",
        )
        self.assertEqual(
            status_headline(READY, 5, PVZ),
            f"Ваши 5 посылок ждут вас в ПВЗ «{PVZ}»",
        )

    def test_one_package_is_singular(self):
        self.assertEqual(status_headline(IU, 1), "Ваша 1 посылка принята на нашем складе в Китае")
        self.assertEqual(status_headline(TRANSIT, 1), "Ваша 1 посылка покинула Китай и едет к вам")
        self.assertIn("мы её сортируем", status_headline(AT_PVZ, 1, PVZ))
        self.assertIn("ждёт вас", status_headline(READY, 1, PVZ))

    def test_china_is_spelled_right(self):
        for status in STATUSES:
            for text in (status_headline(status, 5, PVZ), widget_html(status, 5, TRACKS, PVZ)):
                self.assertNotIn("Китайе", text)
                self.assertNotIn("Китайя", text)

    def test_missing_pvz_does_not_repeat_itself(self):
        self.assertIn("прибыли в ваш ПВЗ,", status_headline(AT_PVZ, 2))
        self.assertEqual(status_headline(READY, 2), "Ваши 2 посылки ждут вас в вашем ПВЗ")

    def test_unknown_status_falls_back_to_warehouse(self):
        self.assertEqual(theme_status("PROBLEM"), IU)
        self.assertEqual(theme_status(None), IU)
        self.assertEqual(theme_status(" in_stock "), AT_PVZ)
        self.assertEqual(theme_status("ISSUED"), READY)


class WidgetHtmlTests(unittest.TestCase):
    def test_every_theme_fits_the_telegram_limit(self):
        for status in STATUSES:
            for count in (1, 5, 137):
                html = widget_html(
                    status,
                    count,
                    NAMED_TRACKS,
                    LONG_PVZ,
                    "https://t.me/cargo365plus_bot?startapp=packages",
                )
                self.assertTrue(html_fits(html), f"{status} {count}: {packed_size(html)}")
                self.assertLess(packed_size(html), 3800, status)

    def test_card_shows_count_place_and_opens_mini_app(self):
        html = build_card(TRACKS, READY, PVZ)
        self.assertIn('<b id="n">5</b>', html)
        self.assertIn("посылок ждут вас в ПВЗ", html)
        self.assertIn(PVZ, html)
        self.assertIn("openTelegramLink", html)
        self.assertIn("startapp=packages", html)
        self.assertNotIn("app.dropwork.work", html)

    def test_sorting_card_promises_the_ready_notice(self):
        self.assertIn(SORTING_HINT, widget_html(AT_PVZ, 2, TRACKS, PVZ))
        self.assertNotIn(SORTING_HINT, widget_html(READY, 2, TRACKS, PVZ))

    def test_route_pills_are_gone(self):
        html = widget_html(TRANSIT, 2, TRACKS, PVZ)
        for label in ("Дорога</span>", "Выдача</span>", 'class="steps"'):
            self.assertNotIn(label, html)

    def test_only_system_fonts_and_no_network(self):
        for status in STATUSES:
            html = widget_html(status, 2, TRACKS, PVZ)
            self.assertNotIn("Onest", html)
            self.assertNotIn("@font-face", html)
            self.assertNotIn("http://", html)
            self.assertNotIn("text-shadow", html)

    def test_track_list_is_short_and_counts_the_rest(self):
        html = widget_html(IU, 12, TRACKS, PVZ)
        self.assertEqual(html.count("data-t="), MAX_TRACK_ROWS)
        self.assertIn(f"и ещё {12 - MAX_TRACK_ROWS}", html)
        self.assertNotIn("и ещё", widget_html(IU, 2, TRACKS[:2], PVZ))

    def test_track_rows_show_name_without_copy(self):
        html = widget_html(READY, 3, NAMED_TRACKS, PVZ)
        self.assertIn("Наушники", html)
        self.assertIn("Кроссовки", html)
        self.assertIn("Чехол для телефона", html)
        self.assertIn("YT1082456712301", html)
        self.assertNotIn("copyText", html)
        self.assertNotIn('class="cp"', html)
        self.assertNotIn("копировать", html)
        self.assertTrue(html_fits(html))

    def test_tracks_and_place_cannot_break_the_markup(self):
        self.assertEqual(clean_track('YT1"><script>'), "YT1script")
        self.assertEqual(clean_name("  Наушники   Xiaomi  "), "Наушники Xiaomi")
        self.assertTrue(len(clean_name("а" * 80)) <= 36)
        html = widget_html(
            READY,
            1,
            [{"track": 'YT1"><script>alert(1)</script>', "name": '<b>Наушники</b>'}],
            '<b>ПВЗ</b>',
        )
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<b>ПВЗ</b>", html)
        self.assertNotIn("<b>Наушники</b>", html)
        self.assertIn("&lt;b&gt;ПВЗ&lt;/b&gt;", html)
        self.assertIn("&lt;b&gt;Наушники&lt;/b&gt;", html)

    def test_card_without_tracks_still_draws(self):
        html = widget_html(IU, 0, [], "")
        self.assertIn('<b id="n">1</b>', html)
        self.assertIn("посылка принята", html)
        self.assertTrue(html_fits(html))


class LanguageTests(unittest.TestCase):
    def test_tajik_and_uzbek_sentences_reuse_app_wording(self):
        self.assertEqual(status_headline(IU, 5, PVZ, "tj"), "5 баста дар анбори Чин қабул шуданд")
        self.assertEqual(status_headline(IU, 1, PVZ, "tj"), "Бастаи шумо дар анбори Чин қабул шуд")
        self.assertEqual(status_headline(READY, 3, PVZ, "tj"), f"3 бастаро дар {PVZ} гирифтан мумкин аст")
        self.assertEqual(status_headline(IU, 5, PVZ, "uz"), "5 та посылка Хитой омборида қабул қилинди")
        self.assertEqual(status_headline(READY, 1, PVZ, "uz"), f"Посылкангизни {PVZ} дан олиб кетиш мумкин")
        self.assertIn(f"ба {PVZ} расиданд", status_headline(AT_PVZ, 2, PVZ, "tj"))
        self.assertIn(f"{PVZ} га етиб келди", status_headline(AT_PVZ, 2, PVZ, "uz"))

    def test_unknown_language_reads_russian_and_tg_reads_tajik(self):
        self.assertEqual(status_headline(IU, 5, PVZ, "en"), status_headline(IU, 5, PVZ))
        self.assertEqual(status_headline(IU, 5, PVZ, None), status_headline(IU, 5, PVZ))
        self.assertEqual(status_headline(IU, 5, PVZ, "tg"), status_headline(IU, 5, PVZ, "tj"))

    def test_missing_pvz_never_leaves_a_hole(self):
        for lang in ("ru", "tj", "uz"):
            for status in STATUSES:
                for count in (1, 4):
                    text = status_headline(status, count, None, lang)
                    self.assertNotIn("{", text)
                    self.assertNotIn("  ", text)
                    self.assertNotIn("None", text)

    def test_translated_card_has_no_russian_ui(self):
        for lang, button in (("tj", "Бастаҳои ман"), ("uz", "Менинг посылкаларим")):
            for status in STATUSES:
                html = widget_html(status, 12, NAMED_TRACKS, PVZ, "https://t.me/x?startapp=packages", lang)
                self.assertIn(button, html)
                for russian in ("Мои посылки", "копировать", "скопировано", "и ещё", "посылок", SORTING_HINT):
                    self.assertNotIn(russian, html, f"{lang} {status}")
                self.assertNotIn("@C", html)

    def test_translated_cards_fit_the_limit(self):
        for lang in ("tj", "uz"):
            for status in STATUSES:
                html = widget_html(
                    status,
                    137,
                    NAMED_TRACKS,
                    LONG_PVZ,
                    "https://t.me/cargo365plus_bot?startapp=packages",
                    lang,
                )
                self.assertLess(packed_size(html), 3800, f"{lang} {status}")

    def test_road_chip_names_the_country_in_the_card_language(self):
        self.assertIn("Чин → Тоҷикистон", widget_html(TRANSIT, 2, TRACKS, "", "", "tj"))
        self.assertIn("Хитой → Тожикистон", widget_html(TRANSIT, 2, TRACKS, "", "", "uz"))
        self.assertIn("Китай → Таджикистан", widget_html(TRANSIT, 2, TRACKS, "", "", "ru"))


class RequestTests(unittest.TestCase):
    def test_caption_repeats_the_sentence_in_the_client_language(self):
        body = widget_request(42, TRACKS, READY, PVZ, lang="uz", with_caption=True)
        self.assertEqual(body["chat_id"], 42)
        self.assertEqual(body["caption"], f"5 та посылкани {PVZ} дан олиб кетиш мумкин")
        self.assertIn("Менинг посылкаларим", body["html"])

    def test_caption_can_be_switched_off(self):
        body = widget_request(42, TRACKS, READY, PVZ, with_caption=False)
        self.assertNotIn("caption", body)

    def test_nobody_is_filtered_out_by_id(self):
        self.assertIsNotNone(widget_request(999000111, TRACKS, IU, PVZ))

    def test_blocked_chats_are_recognised(self):
        self.assertTrue(is_unreachable("Forbidden: bot was blocked by the user"))
        self.assertTrue(is_unreachable("Bad Request: chat not found"))
        self.assertTrue(is_unreachable("Forbidden: user is deactivated"))
        self.assertFalse(is_unreachable("Bad Request: WIDGET_HTML_INVALID"))
        self.assertFalse(is_unreachable("Too Many Requests: retry after 3"))
        self.assertFalse(is_unreachable(""))
        self.assertFalse(is_unreachable(None))


class NoticeTests(unittest.IsolatedAsyncioTestCase):
    """Цепочка доставки: карточка, при сбое та же фраза текстом, заблокировавшим не пишем."""

    ROWS = [
        SimpleNamespace(track_number="YT1", status="AT_PVZ", pvz_name=PVZ),
        SimpleNamespace(track_number="YT2", status="AT_PVZ", pvz_name=PVZ),
    ]

    async def _run(self, widget_result, text_result=True, lang="ru"):
        texts = []

        async def fake_text(chat_id, text, reply_markup=None):
            texts.append((chat_id, text))
            return text_result

        posted = []

        async def fake_post(chat_id, tracks, status, pvz=None, count=None, lang="ru"):
            posted.append((chat_id, tracks, status, pvz, count, lang))
            return widget_result

        async def fake_lang(chat_id):
            return lang

        with (
            mock.patch.object(parcel_widget, "_post_widget", fake_post),
            mock.patch.object(parcel_widget, "chat_language", fake_lang),
            mock.patch("services.tg_http.tg_send_message", fake_text),
            mock.patch("builtins.print"),
        ):
            result = await parcel_widget.send_status_notice(77, self.ROWS)
        return result, posted, texts

    async def test_widget_goes_to_any_user_in_their_language(self):
        result, posted, texts = await self._run((True, ""), lang="tj")
        self.assertEqual(result, (True, "widget"))
        self.assertEqual(len(posted), 1)
        chat_id, tracks, status, pvz, count, lang = posted[0]
        self.assertEqual((chat_id, status, pvz, count, lang), (77, "AT_PVZ", PVZ, 2, "tj"))
        self.assertEqual([item["track"] for item in tracks], ["YT1", "YT2"])
        self.assertEqual(texts, [])

    async def test_failed_widget_falls_back_to_the_same_sentence(self):
        result, _posted, texts = await self._run((False, "Bad Request: WIDGET_HTML_INVALID"))
        self.assertEqual(result, (True, "text"))
        self.assertEqual(texts, [(77, status_headline(AT_PVZ, 2, PVZ))])

    async def test_blocked_user_gets_no_second_attempt(self):
        result, _posted, texts = await self._run((False, "Forbidden: bot was blocked by the user"))
        self.assertEqual(result, (False, UNREACHABLE))
        self.assertEqual(texts, [])

    async def test_total_failure_is_reported_so_the_ping_can_run(self):
        result, _posted, texts = await self._run((False, "Bad Gateway"), text_result=False)
        self.assertEqual(result, (False, "Bad Gateway"))
        self.assertEqual(len(texts), 1)


if __name__ == "__main__":
    unittest.main()
