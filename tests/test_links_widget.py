import unittest
from unittest import mock

from datetime import datetime
from zoneinfo import ZoneInfo

from services.links_widget import (
    INSTAGRAM_URL,
    SEND_HOUR,
    SEND_WEEKDAY,
    SITE_URL,
    TIKTOK_URL,
    links_request,
    pvz_chat_url,
    run_links_widget_wave,
    send_links_notice,
    wants_links_card,
)
from services.links_widget_html import links_html
from services.links_widget_text import links_caption
from services.parcel_widget import PILOT_USER_IDS, UNREACHABLE
from services.parcel_widget_html import html_fits, packed_size
from services import links_widget

PILOT = sorted(PILOT_USER_IDS)[0]
PVZ = "https://t.me/Azflash25"


class LinksTextTests(unittest.TestCase):
    def test_caption_asks_to_subscribe(self):
        text = links_caption("ru")
        self.assertIn("Подпишитесь", text)
        self.assertIn("Тикток", text)

    def test_translated_captions_have_no_russian_lead(self):
        self.assertNotIn("пункта выдачи", links_caption("tj"))
        self.assertNotIn("пункта выдачи", links_caption("uz"))


class LinksUrlTests(unittest.TestCase):
    def test_social_urls_are_the_app_links(self):
        self.assertEqual(TIKTOK_URL, "https://www.tiktok.com/@droptjk")
        self.assertEqual(INSTAGRAM_URL, "https://www.instagram.com/droptjk")
        self.assertEqual(SITE_URL, "https://www.dropwork.work")
        for url in (TIKTOK_URL, INSTAGRAM_URL, SITE_URL):
            self.assertLessEqual(len(url), 256)
            self.assertTrue(url.startswith("https://"))

    def test_pvz_chat_is_a_telegram_username(self):
        self.assertEqual(pvz_chat_url("@Azflash25"), "https://t.me/Azflash25")
        self.assertEqual(pvz_chat_url("ernazarzade"), "https://t.me/ernazarzade")
        self.assertIsNone(pvz_chat_url(""))
        self.assertIsNone(pvz_chat_url("12345"))
        self.assertIsNone(pvz_chat_url("bad name"))


class LinksHtmlTests(unittest.TestCase):
    def test_card_opens_apps_and_pvz_chat(self):
        html = links_html(TIKTOK_URL, INSTAGRAM_URL, SITE_URL, PVZ, "ru")
        self.assertTrue(html_fits(html), packed_size(html))
        self.assertLess(packed_size(html), 3800)
        self.assertIn("openLink('https://www.tiktok.com/@droptjk')", html)
        self.assertIn("openLink('https://www.instagram.com/droptjk')", html)
        self.assertIn("openLink('https://www.dropwork.work')", html)
        self.assertIn("openTelegramLink('https://t.me/Azflash25')", html)
        self.assertIn("animation:fly 3.6s ease-in-out infinite", html)
        self.assertIn("подпишитесь на нас", html)
        self.assertIn('class="row"', html)
        self.assertIn('aria-label="Написать в ПВЗ"', html)
        self.assertNotIn(">Написать в ПВЗ<", html)
        self.assertNotIn(">TikTok<", html)
        self.assertIn('id="tt"', html)
        self.assertIn("#25F4EE", html)
        self.assertNotIn("instagram://", html)
        self.assertNotIn("tiktok://", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("copyText", html)

    def test_without_pvz_there_is_no_support_button(self):
        html = links_html(TIKTOK_URL, INSTAGRAM_URL, SITE_URL, "", "ru")
        self.assertNotIn('id="pv"', html)
        self.assertNotIn("openTelegramLink", html)
        self.assertTrue(html_fits(html), packed_size(html))

    def test_translated_cards_fit(self):
        for lang, button in (("tj", "Ба ПВЗ навиштан"), ("uz", "ПВЗга ёзиш")):
            html = links_html(TIKTOK_URL, INSTAGRAM_URL, SITE_URL, PVZ, lang)
            self.assertIn(f'aria-label="{button}"', html)
            self.assertNotIn("Написать в ПВЗ", html)
            self.assertLess(packed_size(html), 3800, lang)


class LinksRequestTests(unittest.TestCase):
    def test_request_carries_card_and_caption(self):
        body = links_request(PILOT, "ru", PVZ, with_caption=True)
        self.assertEqual(body["chat_id"], PILOT)
        self.assertIn("Подпишитесь", body["caption"])
        self.assertIn("tiktok.com/@droptjk", body["html"])
        self.assertIn("t.me/Azflash25", body["html"])

    def test_any_client_is_eligible(self):
        self.assertTrue(wants_links_card(PILOT))
        self.assertTrue(wants_links_card(999000111))
        self.assertFalse(wants_links_card(None))
        self.assertFalse(wants_links_card(0))


class LinksNoticeTests(unittest.IsolatedAsyncioTestCase):
    async def _run(self, chat_id, widget_result, text_result=True, lang="ru", pvz=PVZ):
        texts, posted = [], []

        async def fake_text(chat, text, reply_markup=None):
            texts.append((chat, text, reply_markup))
            return text_result

        async def fake_post(body):
            posted.append(body)
            return widget_result

        async def fake_lang(chat):
            return lang

        async def fake_pvz(chat):
            return pvz

        with (
            mock.patch.object(links_widget, "post_widget_body", fake_post),
            mock.patch.object(links_widget, "chat_language", fake_lang),
            mock.patch.object(links_widget, "user_pvz_chat", fake_pvz),
            mock.patch("services.tg_http.tg_send_message", fake_text),
            mock.patch("builtins.print"),
        ):
            result = await send_links_notice(chat_id)
        return result, posted, texts

    async def test_pilot_gets_the_widget(self):
        result, posted, texts = await self._run(PILOT, (True, ""))
        self.assertEqual(result, (True, "widget"))
        self.assertEqual(posted[0]["chat_id"], PILOT)
        self.assertIn("openLink('https://www.tiktok.com/@droptjk')", posted[0]["html"])
        self.assertEqual(texts, [])

    async def test_any_client_gets_the_widget(self):
        result, posted, texts = await self._run(999000111, (True, ""))
        self.assertEqual(result, (True, "widget"))
        self.assertEqual(posted[0]["chat_id"], 999000111)
        self.assertEqual(texts, [])

    async def test_widget_failure_falls_back_to_text(self):
        result, posted, texts = await self._run(PILOT, (False, "bad html"))
        self.assertEqual(result, (True, "text"))
        self.assertEqual(len(posted), 1)
        self.assertEqual(texts[0][0], PILOT)
        urls = [button["url"] for row in texts[0][2]["inline_keyboard"] for button in row]
        self.assertEqual(urls[0], TIKTOK_URL)
        self.assertIn(PVZ, urls)

    async def test_unreachable_is_not_retried_as_text(self):
        result, posted, texts = await self._run(PILOT, (False, "Forbidden: bot was blocked by the user"))
        self.assertEqual(result, (False, UNREACHABLE))
        self.assertEqual(texts, [])


class LinksWaveTests(unittest.IsolatedAsyncioTestCase):
    async def test_other_days_do_nothing(self):
        wednesday = datetime(2026, 11, 11, SEND_HOUR, 5, tzinfo=ZoneInfo("Asia/Dushanbe"))
        self.assertNotEqual(wednesday.weekday(), SEND_WEEKDAY)
        with mock.patch.object(links_widget, "send_links_notice", mock.AsyncMock()) as send:
            result = await run_links_widget_wave(wednesday)
        self.assertEqual(result["skipped"], "not_saturday")
        send.assert_not_called()

    async def test_before_nine_does_nothing(self):
        early = datetime(2026, 11, 14, SEND_HOUR - 1, 0, tzinfo=ZoneInfo("Asia/Dushanbe"))
        self.assertEqual(early.weekday(), SEND_WEEKDAY)
        with mock.patch.object(links_widget, "send_links_notice", mock.AsyncMock()) as send:
            result = await run_links_widget_wave(early)
        self.assertEqual(result["skipped"], "too_early")
        send.assert_not_called()

    async def test_sends_once_per_saturday_morning(self):
        late = datetime(2026, 11, 14, SEND_HOUR, 5, tzinfo=ZoneInfo("Asia/Dushanbe"))
        sent_for = []
        already = set()

        async def fake_send(uid, fallback=True):
            sent_for.append(uid)
            return True, "widget"

        async def fake_already(session, uid, day):
            return (uid, day) in already

        async def fake_mark(session, uid, day):
            already.add((uid, day))

        class FakeSession:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def commit(self):
                return None

        with (
            mock.patch.object(links_widget, "async_session", lambda: FakeSession()),
            mock.patch.object(links_widget, "_ensure_log_table", mock.AsyncMock()),
            mock.patch.object(links_widget, "_already_sent", fake_already),
            mock.patch.object(links_widget, "_mark_sent", fake_mark),
            mock.patch.object(links_widget, "_client_ids", mock.AsyncMock(return_value=[11, 22])),
            mock.patch.object(links_widget, "send_links_notice", fake_send),
            mock.patch("builtins.print"),
        ):
            first = await run_links_widget_wave(late)
            second = await run_links_widget_wave(late)

        self.assertEqual(first["sent"], 2)
        self.assertEqual(second["sent"], 0)
        self.assertEqual(sent_for, [11, 22])

    async def test_stops_when_telegram_rejects_every_widget(self):
        late = datetime(2026, 11, 14, SEND_HOUR, 5, tzinfo=ZoneInfo("Asia/Dushanbe"))
        calls = []

        async def fake_send(uid, fallback=True):
            calls.append((uid, fallback))
            return False, "Bad Request: INPUT_MEDIA_WIDGET_NOT_ALLOWED"

        class FakeSession:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def commit(self):
                return None

        with (
            mock.patch.object(links_widget, "async_session", lambda: FakeSession()),
            mock.patch.object(links_widget, "_ensure_log_table", mock.AsyncMock()),
            mock.patch.object(links_widget, "_already_sent", mock.AsyncMock(return_value=False)),
            mock.patch.object(links_widget, "_mark_sent", mock.AsyncMock()),
            mock.patch.object(links_widget, "_client_ids", mock.AsyncMock(return_value=[11, 22, 33, 44])),
            mock.patch.object(links_widget, "send_links_notice", fake_send),
            mock.patch("builtins.print"),
        ):
            result = await run_links_widget_wave(late)

        self.assertEqual(result["skipped"], "widgets_blocked")
        self.assertEqual(calls, [(11, False), (22, False), (33, False)])
