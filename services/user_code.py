"""
Уникальный код пользователя для склада ИУ.

Формат новых кодов: «{метка ПВЗ} {5 символов}»
Метка фиксирована по привязке: Худжанд (pvz_id=1) → KH1, Спитамен (pvz_id=2) → SP1.
Пример: KH1 HG87W, SP1 XK9P2.

Старые коды (только 5 символов без префикса) поддерживаются в поиске и миграцией
migrate_user_code_prefix_format.py.
"""
from __future__ import annotations

import random
import re
from sqlalchemy import text

from database.db import async_session

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # без O, I, 0, 1


def _letters_from_prefix(code_prefix: str | None) -> str:
    if not code_prefix or not str(code_prefix).strip():
        return "P"
    m = re.match(r"^([A-Za-z]+)", str(code_prefix).strip())
    return m.group(1).upper() if m else "P"


# Визуальная сортировка на складе: не «буквы + id строки в БД», а фиксированные KH1 / SP1.
PVZ_USER_CODE_LABEL: dict[int, str] = {
    1: "KH1",
    2: "SP1",
}


def pvz_label_for_user_code(pvz_id: int | None, code_prefix: str | None) -> str:
    """Метка ПВЗ в коде: KH1, SP1; NP0 если ПВЗ не выбран. Для новых ПВЗ — буквы из prefix + «1»."""
    if pvz_id is None:
        return "NP0"
    pid = int(pvz_id)
    if pid in PVZ_USER_CODE_LABEL:
        return PVZ_USER_CODE_LABEL[pid]
    return f"{_letters_from_prefix(code_prefix)}1"


def normalize_user_code_for_lookup(term: str) -> str:
    """Убирает пробелы, верхний регистр — для сравнения в SQL."""
    return "".join((term or "").upper().split())


def _generate_suffix() -> str:
    return "".join(random.choices(ALPHABET, k=5))


def is_user_code_substring_search(term: str) -> bool:
    """
    Запрос по части уникального кода (префикс KH1/SP1, NP0, часть суффикса).
    Только латиница и цифры, минимум 3 символа, есть хотя бы одна буква
    (чтобы не перехватывать поиск по телефону из одних цифр).
    """
    t = (term or "").strip()
    if not t:
        return False
    nc = normalize_user_code_for_lookup(t)
    if len(nc) < 3 or len(nc) > 24:
        return False
    if not re.search(r"[A-Z]", nc):
        return False
    return bool(re.match(r"^[A-Z0-9]+$", nc))


def looks_like_user_code(term: str) -> bool:
    """
    Старый формат: ровно 5 символов из ALPHABET.
    Новый: буквы + цифры префикса ПВЗ и 5 символов суффикса (пробелы не обязательны).
    """
    t = (term or "").strip()
    if not t:
        return False
    compact = normalize_user_code_for_lookup(t)
    if len(compact) == 5 and all(c in ALPHABET for c in compact):
        return True
    return bool(re.match(r"^[A-Z]+\d+[A-Z0-9]{5}$", compact))


async def assign_user_code(user_id: int) -> str:
    """
    Присваивает и сохраняет user_code пользователю.
    Если код уже есть — возвращает существующий.
    """
    async with async_session() as session:
        existing = (
            await session.execute(
                text("SELECT user_code FROM users WHERE user_id = :uid"),
                {"uid": user_id},
            )
        ).scalar()

        if existing:
            return existing

        row = (
            await session.execute(
                text(
                    """
                    SELECT u.pvz_id, p.code_prefix
                    FROM users u
                    LEFT JOIN pvz p ON p.id = u.pvz_id
                    WHERE u.user_id = :uid
                    """
                ),
                {"uid": user_id},
            )
        ).fetchone()
        if not row:
            raise RuntimeError(f"Пользователь {user_id} не найден при выдаче user_code")

        pvz_id, code_prefix = row[0], row[1]
        label = pvz_label_for_user_code(
            int(pvz_id) if pvz_id is not None else None,
            str(code_prefix) if code_prefix is not None else None,
        )

        for _ in range(50):
            full = f"{label} {_generate_suffix()}"
            nc = normalize_user_code_for_lookup(full)
            exists = (
                await session.execute(
                    text(
                        """
                        SELECT 1 FROM users
                        WHERE REPLACE(UPPER(COALESCE(user_code, '')), ' ', '') = :nc
                        """
                    ),
                    {"nc": nc},
                )
            ).fetchone()
            if not exists:
                await session.execute(
                    text("UPDATE users SET user_code = :code WHERE user_id = :uid"),
                    {"code": full, "uid": user_id},
                )
                await session.commit()
                return full

        raise RuntimeError("Не удалось сгенерировать уникальный user_code за 50 попыток")


async def ensure_user_code_matches_pvz(user_id: int) -> str | None:
    """
    Если у пользователя уже есть user_code, но он в формате NP0 или с неверным префиксом
    относительно выбранного pvz_id — исправляет префикс, сохраняя 5-символьный суффикс.

    Возвращает актуальный user_code (или None, если его нет и pvz_id не выбран).
    """
    async with async_session() as session:
        row = (
            await session.execute(
                text(
                    """
                    SELECT u.user_code, u.pvz_id, p.code_prefix
                    FROM users u
                    LEFT JOIN pvz p ON p.id = u.pvz_id
                    WHERE u.user_id = :uid
                    """
                ),
                {"uid": user_id},
            )
        ).fetchone()

        if not row:
            return None

        user_code, pvz_id, code_prefix = row[0], row[1], row[2]
        if pvz_id is None:
            return user_code

        desired = pvz_label_for_user_code(int(pvz_id), str(code_prefix) if code_prefix else None)

        if not user_code:
            # ПВЗ выбран — можно выдать новый код
            # (генерация сразу с правильным desired префиксом)
            return await assign_user_code(user_id)

        uc = str(user_code).strip()
        compact = normalize_user_code_for_lookup(uc)

        # старый формат: 5 символов → просто добавляем префикс
        if len(compact) == 5 and all(c in ALPHABET for c in compact):
            new_code = f"{desired} {compact}"
            await session.execute(
                text("UPDATE users SET user_code = :c WHERE user_id = :uid"),
                {"c": new_code, "uid": user_id},
            )
            await session.commit()
            return new_code

        # новый формат: <LABEL><SUFFIX5>
        m = re.match(r"^([A-Z]+\d+)([A-Z0-9]{5})$", compact)
        if not m:
            return uc

        current_label = m.group(1)
        suffix = m.group(2)
        if current_label != desired:
            new_code = f"{desired} {suffix}"
            await session.execute(
                text("UPDATE users SET user_code = :c WHERE user_id = :uid"),
                {"c": new_code, "uid": user_id},
            )
            await session.commit()
            return new_code

        return uc


async def backfill_missing_user_codes() -> int:
    """
    Выдаёт user_code всем, у кого он ещё NULL (например старые аккаунты).
    Возвращает количество выданных кодов.
    """
    async with async_session() as session:
        result = await session.execute(
            text("SELECT user_id FROM users WHERE user_code IS NULL ORDER BY user_id")
        )
        ids = [row[0] for row in result.fetchall()]

    n = 0
    for uid in ids:
        await assign_user_code(int(uid))
        n += 1
    return n


async def fix_np0_prefixes_for_users_with_pvz() -> int:
    """Однократно чинит user_code вида NP0 XXXXX для тех, у кого уже выбран pvz_id."""
    async with async_session() as session:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT user_id
                    FROM users
                    WHERE pvz_id IS NOT NULL
                      AND user_code IS NOT NULL
                      AND TRIM(user_code) <> ''
                      AND REPLACE(UPPER(user_code), ' ', '') LIKE 'NP0%'
                    """
                )
            )
        ).fetchall()

    n = 0
    for (uid,) in rows:
        await ensure_user_code_matches_pvz(int(uid))
        n += 1
    return n


async def get_user_code(user_id: int) -> str | None:
    """Возвращает user_code пользователя или None."""
    async with async_session() as session:
        return (
            await session.execute(
                text("SELECT user_code FROM users WHERE user_id = :uid"),
                {"uid": user_id},
            )
        ).scalar()
