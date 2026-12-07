"""
Сервис конкурса (giveaway).

Таблица:  giveaway_participants (telegram_id, instagram_username, created_at)
Билеты:   считаются динамически по порогам, не хранятся в БД.
Рефералы: используется существующая логика users.User.referral_id.
"""

import random
import urllib.parse
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import text as sql_text

from database.db import async_session

if TYPE_CHECKING:
    from aiogram import Bot

# Дата окончания конкурса (27 марта 2026, конец дня по TJ UTC+5 = 19:00 UTC)
GIVEAWAY_END_DT = datetime(2026, 3, 27, 19, 0, 0, tzinfo=timezone.utc)
GIVEAWAY_INSTAGRAM_URL = "https://instagram.com/droptjk"
# Включено вручную: конкурс завершён, показываем только итоги.
GIVEAWAY_FORCE_CLOSED = True

# Тексты для мини-приложения (совпадают с промо в боте)
GIVEAWAY_PRIZES_HEADLINE = "15 кг · 10 кг · 5 кг"
GIVEAWAY_PRIZES_SUBTITLE = "Бесплатная доставка из Китая — три призовых места"

# ---------------------------------------------------------------------------
# Конфигурация порогов
# ---------------------------------------------------------------------------

TICKET_THRESHOLDS: list[int] = [1, 3, 6, 10, 15, 21]


def calc_tickets(referral_count: int) -> int:
    """Количество билетов = число порогов, которые <= referral_count."""
    return sum(1 for t in TICKET_THRESHOLDS if t <= referral_count)


def next_threshold(referral_count: int) -> Optional[int]:
    """Ближайший порог, который ещё не достигнут. None если все пройдены."""
    for t in TICKET_THRESHOLDS:
        if t > referral_count:
            return t
    return None


def is_giveaway_closed(now: Optional[datetime] = None) -> bool:
    """Единая проверка, завершён ли конкурс."""
    if GIVEAWAY_FORCE_CLOSED:
        return True
    now = now or datetime.now(timezone.utc)
    return now >= GIVEAWAY_END_DT


# ---------------------------------------------------------------------------
# DDL — создание таблицы при первом обращении
# ---------------------------------------------------------------------------

async def ensure_giveaway_table() -> None:
    async with async_session() as session:
        await session.execute(sql_text("""
            CREATE TABLE IF NOT EXISTS giveaway_participants (
                id               SERIAL PRIMARY KEY,
                telegram_id      BIGINT NOT NULL UNIQUE,
                instagram_username TEXT NOT NULL,
                created_at       TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """))
        await session.commit()


# ---------------------------------------------------------------------------
# Работа с участниками
# ---------------------------------------------------------------------------

async def get_referral_count(user_id: int) -> int:
    """Возвращает количество пользователей, которых пригласил user_id."""
    async with async_session() as session:
        result = await session.execute(
            sql_text("SELECT COUNT(*) FROM users WHERE referral_id = :uid"),
            {"uid": user_id},
        )
        return int(result.scalar() or 0)


async def is_participant(user_id: int) -> bool:
    async with async_session() as session:
        result = await session.execute(
            sql_text("SELECT 1 FROM giveaway_participants WHERE telegram_id = :uid"),
            {"uid": user_id},
        )
        return result.scalar() is not None


async def add_participant(user_id: int, instagram: str) -> bool:
    """
    Регистрирует участника.
    Возвращает True — добавлен, False — уже участвует.
    """
    async with async_session() as session:
        existing = await session.execute(
            sql_text("SELECT 1 FROM giveaway_participants WHERE telegram_id = :uid"),
            {"uid": user_id},
        )
        if existing.scalar() is not None:
            return False

        await session.execute(
            sql_text(
                "INSERT INTO giveaway_participants (telegram_id, instagram_username, created_at) "
                "VALUES (:uid, :ig, :ts)"
            ),
            {"uid": user_id, "ig": instagram.lstrip("@"), "ts": datetime.utcnow()},
        )
        await session.commit()
        return True


async def get_participant_instagram(user_id: int) -> Optional[str]:
    async with async_session() as session:
        result = await session.execute(
            sql_text(
                "SELECT instagram_username FROM giveaway_participants WHERE telegram_id = :uid"
            ),
            {"uid": user_id},
        )
        row = result.fetchone()
        return row[0] if row else None


async def auto_enroll_referral_participant(user_id: int, *, min_referrals: int = 1) -> bool:
    """
    Автоматически добавляет пользователя в участников конкурса, если:
      - конкурса ещё не завершены (это нужно решить вызывающей стороне),
      - у пользователя есть минимум рефералов,
      - пользователь ещё не добавлен в таблицу участников.

    Instagram при автодобавлении не заполняем (пустая строка).
    """
    if await is_participant(user_id):
        return False

    ref_count = await get_referral_count(user_id)
    if ref_count < min_referrals:
        return False

    # add_participant сам проверит уникальность telegram_id
    await add_participant(user_id, "")
    return True


async def auto_enroll_all_referrers(*, min_referrals: int = 1) -> int:
    """
    Массово добавляет в giveaway_participants всех пользователей,
    у которых количество приглашённых >= min_referrals и которых
    ещё нет в участниках.

    Возвращает количество НОВЫХ добавленных участников.
    """
    async with async_session() as session:
        result = await session.execute(
            sql_text(
                """
                INSERT INTO giveaway_participants (telegram_id, instagram_username, created_at)
                SELECT u.user_id, '' AS instagram_username, NOW()
                FROM users u
                WHERE (
                    SELECT COUNT(*) FROM users r WHERE r.referral_id = u.user_id
                ) >= :min_refs
                AND NOT EXISTS (
                    SELECT 1
                    FROM giveaway_participants gp
                    WHERE gp.telegram_id = u.user_id
                )
                """
            ),
            {"min_refs": min_referrals},
        )
        await session.commit()
        # Для asyncpg rowcount может быть -1, нормализуем.
        return max(int(result.rowcount or 0), 0)


# ---------------------------------------------------------------------------
# Выбор победителя (с учётом весов = билетов)
# ---------------------------------------------------------------------------

async def pick_winner() -> Optional[dict]:
    """
    Выбирает победителя с весом = количеству билетов.
    Возвращает dict {telegram_id, instagram_username, tickets} или None.
    """
    async with async_session() as session:
        rows = await session.execute(
            sql_text("""
                SELECT gp.telegram_id, gp.instagram_username,
                       (SELECT COUNT(*) FROM users u WHERE u.referral_id = gp.telegram_id) AS ref_count
                FROM giveaway_participants gp
            """)
        )
        participants = rows.fetchall()

    if not participants:
        return None

    pool: list[dict] = []
    for row in participants:
        tid, ig, ref_count = row
        tickets = calc_tickets(int(ref_count or 0))
        if tickets > 0:
            pool.extend([{"telegram_id": tid, "instagram_username": ig, "tickets": tickets}] * tickets)

    if not pool:
        return None

    winner = random.choice(pool)
    return winner


# ---------------------------------------------------------------------------
# Блок промо для встройки в меню
# ---------------------------------------------------------------------------

async def build_giveaway_block(user_id: int, bot: "Bot") -> tuple[Optional[str], Optional[list]]:
    """
    Возвращает (header_text, button_row) для встройки в сообщение меню.
    header_text — текст промо для замены заголовка меню.
    button_row  — список InlineKeyboardButton для добавления в клавиатуру.
    Оба None если конкурс завершён.
    """
    from aiogram.types import InlineKeyboardButton

    now = datetime.now(timezone.utc)
    if is_giveaway_closed(now):
        return None, None
    days_left = (GIVEAWAY_END_DT - now).days

    ref_count = await get_referral_count(user_id)
    already_in = await is_participant(user_id)

    # Автоматически добавляем в конкурс тех, кто пригласил хотя бы 1 друга,
    # но не нажал кнопку "Участвовать".
    if (not already_in) and ref_count >= 1:
        try:
            await auto_enroll_referral_participant(user_id, min_referrals=1)
            already_in = await is_participant(user_id)
        except Exception:
            # Не ломаем меню, если автодобавление не удалось
            pass

    async with async_session() as session:
        total = (await session.execute(
            sql_text("SELECT COUNT(*) FROM giveaway_participants")
        )).scalar() or 0

    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref{user_id}"

    share_text = (
        f"🌸 Участвую в розыгрыше бесплатной доставки из Китая!\n"
        f"Drop Logistics разыгрывает 15 кг + 10 кг + 5 кг.\n"
        f"Регистрируйся по моей ссылке 👇\n"
        f"{ref_link}"
    )
    share_url = (
        "https://t.me/share/url"
        f"?url={urllib.parse.quote(ref_link, safe='')}"
        f"&text={urllib.parse.quote(share_text, safe='')}"
    )

    # --- таймер ---
    if days_left == 0:
        timer = "⏳ <b>Последний день конкурса!</b>"
    else:
        timer = f"⏳ До конца: <b>{days_left} дн.</b>"

    # --- счётчик ---
    if total < 20:
        counter = "⚡️ Конкурс только начался — шансов много!"
    elif total < 100:
        counter = f"🎟 Уже <b>{total}</b> участников"
    else:
        counter = f"🔥 <b>{total}</b> участников в розыгрыше"

    if already_in:
        tickets = calc_tickets(ref_count)
        nxt = next_threshold(ref_count)
        next_line = (
            f"До след. билета: ещё <b>{nxt - ref_count}</b> друг(а)" if nxt
            else "🏆 Все билеты получены!"
        )
        header = (
            f"✅ <b>Ты участвуешь в конкурсе Навруз!</b>\n"
            f"🎟 Билетов: <b>{tickets}</b>  👥 Друзей: <b>{ref_count}</b>  {next_line}\n"
            f"{counter}  •  {timer}\n"
        )
        button_row = [
            InlineKeyboardButton(text="📤 Позвать друзей", url=share_url),
            InlineKeyboardButton(text="📊 Мои шансы", callback_data="giveaway_my_chances"),
        ]
    else:
        if ref_count == 0:
            cta = "😔 Позови хотя бы 1 друга — и сразу получишь билет!"
        elif next_threshold(ref_count) and (next_threshold(ref_count) - ref_count) == 1:
            cta = "⚡️ До следующего билета всего 1 друг — зови!"
        else:
            cta = "🔥 Зови друзей и участвуй в розыгрыше!"

        header = (
            f"🌸 <b>Конкурс Навруз — Drop Logistics!</b>\n"
            f"{cta}\n"
            f"🏆 Призы: <b>15 кг | 10 кг | 5 кг</b> бесплатной доставки\n"
            f"🔗 <code>{ref_link}</code>\n"
            f"{counter}  •  {timer}\n"
        )
        button_row = [
            InlineKeyboardButton(text="📤 Поделиться", url=share_url),
            InlineKeyboardButton(text="🎉 Участвовать", callback_data="menu_giveaway"),
        ]

    return header, button_row
