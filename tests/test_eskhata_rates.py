"""Разбор табло Эсхаты: рубль как в приложении, юань с табло юрлиц."""
import asyncio
import time
import unittest
from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from services import eskhata_rates
from services.eskhata_rates import board_is_current, parse_eskhata_html

HTML = """
<span id="exchange-date">05.10.2026</span>
<div data-tab="rates-tab1">
<table>
<tr><th>Валюта</th><th>Банк покупает</th><th>Банк продает</th><th>Курс НБТ</th></tr>
<tr><td>USD</td><td>9.1600</td><td>9.2600</td><td>9.2262</td></tr>
<tr><td>RUB</td><td>0.0990</td><td>0.1010</td><td>0.1104</td></tr>
</table>
</div>
<div data-tab="tabrates2">
<table>
<tr><th>Валюта</th><th>Банк покупает</th><th>Банк продает</th></tr>
<tr><td>USD</td><td>9.1600</td><td>9.2600</td></tr>
<tr><td>RUB</td><td>0.1094</td><td>0.1115</td></tr>
<tr><td>CNY</td><td>1.3600</td><td>1.3900</td></tr>
</table>
</div>
<div data-tab="tabrates3">
<table>
<tr><th>Валюта</th><th>Банк покупает</th><th>Банк продает</th></tr>
<tr><td>USD</td><td>9.1600</td><td>9.2600</td></tr>
<tr><td>RUB</td><td>0.1094</td><td>0.1114</td></tr>
</table>
</div>
"""


class EskhataBoardTests(unittest.TestCase):
    def test_ruble_follows_app_yuan_follows_legal_board(self):
        parsed = parse_eskhata_html(HTML)
        self.assertEqual(parsed["date"], "2026-10-05")
        self.assertEqual(
            parsed["rates"],
            [
                {"code": "CNY", "somoni": "1.3900"},
                {"code": "RUB", "somoni": "0.1114"},
                {"code": "USD", "somoni": "9.2600"},
            ],
        )

    def test_incomplete_board_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_eskhata_html(HTML.replace("CNY", "EUR"))

    def test_yesterday_board_is_not_current(self):
        today = datetime(2026, 10, 16, 9, 0, tzinfo=ZoneInfo("Asia/Dushanbe"))
        self.assertFalse(board_is_current("2026-10-15", today))
        self.assertTrue(board_is_current("2026-10-16", today))


class EskhataServeStaleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._saved = (eskhata_rates._cache, eskhata_rates._next_try, eskhata_rates._inflight)

    def tearDown(self):
        eskhata_rates._cache, eskhata_rates._next_try, eskhata_rates._inflight = self._saved

    async def test_old_board_is_returned_without_waiting_for_the_bank(self):
        eskhata_rates._cache = {
            "fetched_at": time.monotonic(),
            "payload": {"date": "2026-10-30", "rates": [{"code": "USD", "somoni": "9.2400"}]},
        }
        eskhata_rates._next_try = 0.0
        eskhata_rates._inflight = False
        started = asyncio.Event()
        release = asyncio.Event()

        async def hang():
            started.set()
            await release.wait()
            return "<html></html>"

        with patch.object(eskhata_rates, "_download", hang):
            started_at = time.monotonic()
            got = await eskhata_rates.get_eskhata_rates()
            elapsed = time.monotonic() - started_at
            self.assertLess(elapsed, 0.4)
            self.assertEqual(got["date"], "2026-10-30")
            await asyncio.wait_for(started.wait(), 1)
            release.set()
            await asyncio.sleep(0.05)
