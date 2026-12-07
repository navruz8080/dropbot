"""
Поиск пользователя для админки: один сценарий для «добавить посылку» и «поиск пользователя».

Проблема, которую закрываем: строка из цифр (трек, телефон, длинный номер)
ошибочно обрабатывалась только как Telegram user_id → «пользователь не найден».
"""
from __future__ import annotations

from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from services.user_code import (
    looks_like_user_code,
    normalize_user_code_for_lookup,
    is_user_code_substring_search,
)


def _looks_like_telegram_user_id(term: str) -> bool:
    """Только если похоже на реальный tg id, а не на трек/карго-номер из цифр."""
    if not term.isdigit():
        return False
    n = len(term)
    # Типичные user_id: от ~5 до 15 цифр; длиннее — чаще трек/штрихкод, не id.
    return 5 <= n <= 15


async def lookup_users_for_package_add(session: AsyncSession, search_term: str) -> list:
    """
    Строки результата: user_id, full_name, phone, pvz_id, user_code
    """
    st = (search_term or "").strip()
    if not st:
        return []

    # 1) Явный Telegram ID
    if _looks_like_telegram_user_id(st):
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, pvz_id, user_code
                FROM users WHERE user_id = :uid
                """
            ),
            {"uid": int(st)},
        )
        row = r.first()
        if row:
            return [row]

    # 2) Код пользователя — точное совпадение (старый 5 символов или новый: KH1 HG87W)
    if looks_like_user_code(st):
        nc = normalize_user_code_for_lookup(st)
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, pvz_id, user_code
                FROM users
                WHERE REPLACE(UPPER(COALESCE(user_code, '')), ' ', '') = :nc
                """
            ),
            {"nc": nc},
        )
        rows = r.fetchall()
        if rows:
            return rows

    # 2b) Часть кода: KH1, SP1, NP0, фрагмент суффикса (без полного совпадения)
    if is_user_code_substring_search(st):
        nc = normalize_user_code_for_lookup(st)
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, pvz_id, user_code
                FROM users
                WHERE user_code IS NOT NULL
                  AND TRIM(user_code) <> ''
                  AND REPLACE(UPPER(COALESCE(user_code, '')), ' ', '') LIKE '%' || :nc || '%'
                LIMIT 20
                """
            ),
            {"nc": nc},
        )
        rows = r.fetchall()
        if rows:
            return rows

    # 3) Телефон (+ или достаточно цифр для поиска по номеру)
    digits = "".join(c for c in st if c.isdigit())
    if st.startswith("+") or (digits and len(digits) >= 9):
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, pvz_id, user_code
                FROM users WHERE phone LIKE :p LIMIT 10
                """
            ),
            {"p": f"%{st}%"},
        )
        rows = r.fetchall()
        if rows:
            return rows

    # 4) Короткие только цифры — не как id, но как часть телефона
    if st.isdigit() and len(st) >= 6:
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, pvz_id, user_code
                FROM users WHERE phone LIKE :p LIMIT 10
                """
            ),
            {"p": f"%{st}%"},
        )
        rows = r.fetchall()
        if rows:
            return rows

    # 5) ФИО
    r = await session.execute(
        sql_text(
            """
            SELECT user_id, full_name, phone, pvz_id, user_code
            FROM users WHERE full_name ILIKE :q LIMIT 10
            """
        ),
        {"q": f"%{st}%"},
    )
    return r.fetchall()


async def lookup_users_for_profile_search(session: AsyncSession, search_term: str) -> list:
    """
    Строки: user_id, full_name, phone, username, bonus_balance, created_at, user_code
    """
    st = (search_term or "").strip()
    if not st:
        return []

    # 1) Telegram ID
    if _looks_like_telegram_user_id(st):
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, username, bonus_balance, created_at, user_code
                FROM users WHERE user_id = :uid
                """
            ),
            {"uid": int(st)},
        )
        row = r.first()
        if row:
            return [row]

    # 2) Код — точное совпадение
    if looks_like_user_code(st):
        nc = normalize_user_code_for_lookup(st)
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, username, bonus_balance, created_at, user_code
                FROM users
                WHERE REPLACE(UPPER(COALESCE(user_code, '')), ' ', '') = :nc
                """
            ),
            {"nc": nc},
        )
        rows = r.fetchall()
        if rows:
            return rows

    # 2b) Часть уникального кода (KH1 / SP1 / фрагмент)
    if is_user_code_substring_search(st):
        nc = normalize_user_code_for_lookup(st)
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, username, bonus_balance, created_at, user_code
                FROM users
                WHERE user_code IS NOT NULL
                  AND TRIM(user_code) <> ''
                  AND REPLACE(UPPER(COALESCE(user_code, '')), ' ', '') LIKE '%' || :nc || '%'
                LIMIT 20
                """
            ),
            {"nc": nc},
        )
        rows = r.fetchall()
        if rows:
            return rows

    # 3) Телефон
    digits = "".join(c for c in st if c.isdigit())
    if st.startswith("+") or (digits and len(digits) >= 9):
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, username, bonus_balance, created_at, user_code
                FROM users WHERE phone LIKE :p LIMIT 10
                """
            ),
            {"p": f"%{st}%"},
        )
        rows = r.fetchall()
        if rows:
            return rows

    if st.isdigit() and len(st) >= 6:
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, username, bonus_balance, created_at, user_code
                FROM users WHERE phone LIKE :p LIMIT 10
                """
            ),
            {"p": f"%{st}%"},
        )
        rows = r.fetchall()
        if rows:
            return rows

    r = await session.execute(
        sql_text(
            """
            SELECT user_id, full_name, phone, username, bonus_balance, created_at, user_code
            FROM users WHERE full_name ILIKE :q LIMIT 10
            """
        ),
        {"q": f"%{st}%"},
    )
    return r.fetchall()
