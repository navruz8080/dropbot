import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest import mock
from zoneinfo import ZoneInfo

from services.invite_widget import (
    NOT_PILOT,
    SEND_HOUR,
    invite_request,
    referral_link,
    run_invite_widget_wave,
    share_invite_url,
    wants_invite_card,
)
from services.invite_widget_html import invite_html
from services.invite_widget_text import invite_caption
from services.parcel_widget import PILOT_USER_IDS, UNREACHABLE
from services.parcel_widget_html import html_fits, packed_size
from services import invite_widget

PILOT = sorted(PILOT_USER_IDS)[0]
TZ = ZoneInfo("Asia/Dushanbe")


class InviteTextTests(unittest.TestCase):
    def test_caption_explains_the_perk(self):
        text = invite_caption("ru")
        self.assertIn("ПВЗ", text)
        self.assertIn("0,5 кг", text)
        self.assertIn("15 сомони", text)

    def test_translated_captions_have_no_russian(self):
        for lang in ("tj", "uz"):
            text = invite_caption(lang)
            self.assertNotIn("скидка", text)
            self.assertNotIn("доставку", text)


class InviteHtmlTests(unittest.TestCase):
    def test_card_fits_and_shares_personal_link(self):
        share = share_invite_url(PILOT, "ru")
        html = invite_html(share, "ru")
        self.assertTrue(html_fits(html), packed_size(html))
        self.assertLess(packed_size(html), 3800)
        self.assertIn("5%", html)
        self.assertIn("Отправить другу", html)
        self.assertIn("t.me/share/url", html)
        self.assertIn(f"ref{PILOT}", html)
        self.assertNotIn("startapp=bonuses", html)
        self.assertIn("0,5 кг", html)
        self.assertNotIn("copyText", html)
        self.assertNotIn("http://", html)

    def test_translated_cards_fit(self):
        for lang, button in (("tj", "Ба дӯст фиристодан"), ("uz", "Дўстга юбориш")):
            html = invite_html(share_invite_url(PILOT, lang), lang)
            self.assertIn(button, html)
            self.assertNotIn("Отправить другу", html)
            self.assertLess(packed_size(html), 3800, lang)


class InviteRequestTests(unittest.TestCase):
    def test_share_url_is_personal_and_short(self):
        link = referral_link(PILOT)
        self.assertTrue(link.endswith(f"start=ref{PILOT}"))
        share = share_invite_url(PILOT, "ru")
        self.assertLessEqual(len(share), 256)
        self.assertIn("t.me/share/url", share)
        self.assertIn(f"ref{PILOT}", share)

    def test_caption_and_pilot_gate(self):
        body = invite_request(PILOT, "ru", with_caption=True)
        self.assertEqual(body["chat_id"], PILOT)
        self.assertIn("ПВЗ", body["caption"])
        self.assertIn("Отправить другу", body["html"])
        self.assertIn("t.me/share/url", body["html"])
        self.assertTrue(wants_invite_card(PILOT))
        self.assertTrue(wants_invite_card(999000111))
        self.assertFalse(wants_invite_card(None))
        self.assertFalse(wants_invite_card(0))


class InviteSendTests(unittest.IsolatedAsyncioTestCase):
    async def _run(self, chat_id, widget_result, text_result=True, lang="ru"):
        texts = []

        async def fake_text(cid, text, reply_markup=None):
            texts.append((cid, text, reply_markup))
            return text_result

        posted = []

        async def fake_post(body):
            posted.append(body)
            return widget_result

        async def fake_lang(cid):
            return lang

        with (
            mock.patch.object(invite_widget, "post_widget_body", fake_post),
            mock.patch.object(invite_widget, "chat_language", fake_lang),
            mock.patch("services.tg_http.tg_send_message", fake_text),
            mock.patch("builtins.print"),
        ):
            result = await invite_widget.send_invite_notice(chat_id)
        return result, posted, texts

    async def test_any_client_gets_the_card(self):
        result, posted, texts = await self._run(999, (True, ""))
        self.assertEqual(result, (True, "widget"))
        self.assertEqual(posted[0]["chat_id"], 999)
        self.assertEqual(texts, [])

    async def test_widget_goes_to_pilot(self):
        result, posted, texts = await self._run(PILOT, (True, ""), lang="tj")
        self.assertEqual(result, (True, "widget"))
        self.assertEqual(len(posted), 1)
        self.assertEqual(posted[0]["chat_id"], PILOT)
        self.assertEqual(texts, [])

    async def test_fallback_text_and_blocked(self):
        result, _posted, texts = await self._run(PILOT, (False, "Bad Request: WIDGET_HTML_INVALID"))
        self.assertEqual(result, (True, "text"))
        self.assertEqual(texts[0][0], PILOT)
        self.assertIn("ПВЗ", texts[0][1])

        result, _posted, texts = await self._run(PILOT, (False, "Forbidden: bot was blocked by the user"))
        self.assertEqual(result, (False, UNREACHABLE))
        self.assertEqual(texts, [])


class InviteWaveTests(unittest.IsolatedAsyncioTestCase):
    async def test_before_send_hour_does_nothing(self):
        early = datetime(2026, 11, 11, SEND_HOUR - 1, 0, tzinfo=TZ)
        with mock.patch.object(invite_widget, "send_invite_notice", mock.AsyncMock()) as send:
            result = await run_invite_widget_wave(early)
        self.assertEqual(result["skipped"], "too_early")
        send.assert_not_called()

    async def test_sends_once_per_day_to_every_client(self):
        late = datetime(2026, 11, 11, SEND_HOUR + 1, 0, tzinfo=TZ)
        sent_for = []

        async def fake_send(uid, fallback=True):
            sent_for.append(uid)
            return True, "widget"

        class FakeSession:
            def __init__(self):
                self.marked = set()

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def execute(self, *_a, **_k):
                return SimpleNamespace(first=lambda: None)

            async def commit(self):
                return None

        sessions = []

        def fake_session():
            s = FakeSession()
            sessions.append(s)
            return s

        already = set()

        async def fake_already(session, uid, day):
            return (uid, day) in already

        async def fake_mark(session, uid, day):
            already.add((uid, day))

        with (
            mock.patch.object(invite_widget, "async_session", fake_session),
            mock.patch.object(invite_widget, "_ensure_log_table", mock.AsyncMock()),
            mock.patch.object(invite_widget, "_already_sent", fake_already),
            mock.patch.object(invite_widget, "_mark_sent", fake_mark),
            mock.patch.object(invite_widget, "send_invite_notice", fake_send),
            mock.patch.object(invite_widget, "_client_ids", mock.AsyncMock(return_value=[11, 22])),
            mock.patch("builtins.print"),
        ):
            first = await run_invite_widget_wave(late)
            second = await run_invite_widget_wave(late)

        self.assertEqual(first["sent"], 2)
        self.assertEqual(second["sent"], 0)
        self.assertEqual(sent_for, [11, 22])


if __name__ == "__main__":
    unittest.main()
