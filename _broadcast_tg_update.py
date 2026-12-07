"""Разовая рассылка: обновите Telegram, чтобы видеть новые карточки Drop."""
from __future__ import annotations

import asyncio
import sys

from sqlalchemy import text

from database.db import async_session
from services.tg_http import tg_send_message

# Текст для всех: на русском, без Markdown (sendMessage без parse_mode).
MESSAGE = """✨ В Drop появились новые карточки прямо в чате

Живые статусы посылок, оценка выдачи и приглашение друга со скидкой 5% — всё красивее и удобнее, если Telegram свежий.

📱 Рекомендуем обновить Telegram до последней версии в App Store или Google Play — так виджеты и анимации откроются как задумано.

Спасибо, что выбираете Drop. Мы рядом 💚"""


async def user_ids() -> list[int]:
    async with async_session() as session:
        rows = (await session.execute(text("SELECT user_id FROM users"))).fetchall()
    return [int(r[0]) for r in rows if r[0]]


def _out(line: str) -> None:
    sys.stdout.buffer.write((line + "\n").encode("utf-8", errors="replace"))
    sys.stdout.buffer.flush()


async def run(*, dry: bool) -> None:
    ids = await user_ids()
    _out(f"recipients: {len(ids)}")
    _out("--- text ---")
    _out(MESSAGE)
    _out("--- end ---")
    if dry:
        _out("dry-run: not sent")
        return
    ok = 0
    for i, uid in enumerate(ids, 1):
        if await tg_send_message(uid, MESSAGE):
            ok += 1
        if i % 100 == 0:
            _out(f"... {i}/{len(ids)}, ok={ok}")
        await asyncio.sleep(0.04)
    _out(f"done: {ok}/{len(ids)}")


if __name__ == "__main__":
    dry = "--send" not in sys.argv
    asyncio.run(run(dry=dry))
