"""Курс Банка Эсхата: сколько сомони стоит купить 1 единицу валюты.

Колонка «Банк продает» с https://www.eskhata.tj/ (сейчас редирект на eskhata.com).
В приложении Эсхаты рубль — с табло «Денежные переводы», не с кассы.
Юань касса не публикует: он только у юридических лиц, оттуда и берём.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

logger = logging.getLogger(__name__)

ESKHATA_URLS = (
    "https://www.eskhata.tj/",
    "https://eskhata.com/",
)
CACHE_TTL_SEC = 10 * 60
_DISK_PATH = Path(__file__).resolve().parent.parent / "data" / "eskhata_rates.json"
_DUSHANBE = ZoneInfo("Asia/Dushanbe")

_RETAIL_TAB = "rates-tab1"
_LEGAL_TAB = "tabrates2"
_TRANSFER_TAB = "tabrates3"
_ORDER = ("CNY", "RUB", "USD")
_DATE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")

_lock = asyncio.Lock()
_cache: dict = {"fetched_at": 0.0, "payload": None}
# Повторная загрузка идёт в фоне. Ответ с прошлым табло не ждёт сайт банка.
_RETRY_SEC = 3 * 60
_next_try = 0.0
_inflight = False


class _Board(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tab = ""
        self.date = ""
        self._in_date = False
        self._cell: list[str] | None = None
        self._row: list[str] | None = None
        self.tables: dict[str, list[list[str]]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: value or "" for key, value in attrs}
        if tag == "div" and attr.get("data-tab"):
            self.tab = attr["data-tab"]
        if attr.get("id") == "exchange-date":
            self._in_date = True
            self._cell = []
        if tag == "tr" and self.tab:
            self._row = []
        if tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            text = re.sub(r"\s+", " ", "".join(self._cell)).strip()
            if text:
                self._row.append(text)
            self._cell = None
        if tag == "tr" and self._row:
            self.tables.setdefault(self.tab, []).append(self._row)
            self._row = None
        if tag == "span" and self._in_date:
            self.date = re.sub(r"\s+", " ", "".join(self._cell or [])).strip()
            self._in_date = False
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def parse_eskhata_html(html: str) -> dict:
    board = _Board()
    board.feed(html)
    # Касса перезаписывается переводами: там рубль как в приложении Эсхаты.
    # Юань есть только у юрлиц, переводы его не затирают.
    found: dict[str, str] = {}
    found.update(_sell_rates(board.tables.get(_RETAIL_TAB, [])))
    found.update(_sell_rates(board.tables.get(_LEGAL_TAB, [])))
    found.update(_sell_rates(board.tables.get(_TRANSFER_TAB, [])))
    rates = [{"code": code, "somoni": found[code]} for code in _ORDER if code in found]
    if len(rates) != len(_ORDER):
        raise ValueError("eskhata board missing CNY, RUB or USD")
    return {"date": _iso_date(board.date), "rates": rates}


def _sell_rates(rows: list[list[str]]) -> dict[str, str]:
    sell_at = None
    found: dict[str, str] = {}
    for row in rows:
        if sell_at is None:
            for index, cell in enumerate(row):
                if "продает" in cell.lower() or "продаёт" in cell.lower():
                    sell_at = index
            continue
        code = row[0].strip().upper()
        if code not in _ORDER or sell_at >= len(row):
            continue
        found[code] = _money(row[sell_at])
    return found


def _money(raw: str) -> str:
    value = Decimal(raw.replace(",", ".").strip())
    return format(value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "f")


def _iso_date(raw: str) -> str | None:
    match = _DATE_RE.search(raw or "")
    if not match:
        return None
    day, month, year = match.group(1), match.group(2), match.group(3)
    return f"{year}-{month}-{day}"


def board_is_current(board_date: str | None, today: datetime) -> bool:
    """Табло со вчерашней датой не считаем свежим, даже если его скачали недавно."""
    if not board_date:
        return True
    try:
        board = datetime.strptime(board_date, "%Y-%m-%d").date()
    except ValueError:
        return True
    return board >= today.date()


def _fresh(now: float) -> dict | None:
    payload = _cache["payload"]
    if payload is None or now - _cache["fetched_at"] >= CACHE_TTL_SEC:
        return None
    if not board_is_current(payload.get("date"), datetime.now(_DUSHANBE)):
        return None
    return payload


def _upgrade_https(url: str) -> str:
    text = (url or "").strip()
    if text.startswith("http://"):
        return "https://" + text[7:]
    return text


async def _download() -> str:
    """Сайт .tj часто 302 на eskhata.com; follow_redirects на http:// там зависает."""
    timeout = httpx.Timeout(8.0, connect=4.0)
    headers = {"User-Agent": "Mozilla/5.0 DropLogistics/1.0"}
    errors: list[str] = []
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=False) as client:
        for url in ESKHATA_URLS:
            try:
                response = await client.get(url, headers=headers)
                if response.is_redirect:
                    nxt = _upgrade_https(response.headers.get("location") or "")
                    if not nxt:
                        errors.append(f"{url}:empty_redirect")
                        continue
                    response = await client.get(nxt, headers=headers)
                if response.status_code >= 400:
                    errors.append(f"{url}:{response.status_code}")
                    continue
                text = response.text
                if "CNY" not in text and "продает" not in text.lower():
                    errors.append(f"{url}:no_board")
                    continue
                return text
            except Exception as exc:
                errors.append(f"{url}:{type(exc).__name__}")
    raise RuntimeError("eskhata download failed: " + "; ".join(errors))


def _load_disk() -> dict | None:
    try:
        raw = json.loads(_DISK_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("rates"), list):
        return None
    return raw


def _save_disk(payload: dict) -> None:
    try:
        _DISK_PATH.parent.mkdir(parents=True, exist_ok=True)
        _DISK_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError as exc:
        logger.warning("eskhata disk cache write failed: %s", exc)


def _remember(payload: dict) -> dict:
    global _cache
    _cache = {"fetched_at": time.monotonic(), "payload": payload}
    _save_disk(payload)
    return payload


def _schedule_refresh() -> None:
    """Один фоновый запрос раз в несколько минут. Экран при этом не ждёт."""
    global _inflight, _next_try
    now = time.monotonic()
    if _inflight or now < _next_try:
        return
    _inflight = True
    _next_try = now + _RETRY_SEC
    asyncio.create_task(_refresh_background())


async def _refresh_background() -> None:
    global _inflight
    try:
        async with _lock:
            if _fresh(time.monotonic()) is not None:
                return
            try:
                payload = parse_eskhata_html(await _download())
            except Exception as exc:
                logger.warning("eskhata refresh failed: %s", exc)
                return
            _remember(payload)
    finally:
        _inflight = False


async def get_eskhata_rates() -> dict:
    cached = _fresh(time.monotonic())
    if cached is not None:
        return cached
    stale = _cache["payload"]
    if stale is None:
        stale = _load_disk()
        if stale is not None:
            _cache["payload"] = stale
            _cache["fetched_at"] = time.monotonic()
    if stale is not None:
        _schedule_refresh()
        return stale
    async with _lock:
        stale = _cache["payload"] or _load_disk()
        if stale is not None:
            _cache["payload"] = stale
            return stale
        payload = parse_eskhata_html(await _download())
        return _remember(payload)
