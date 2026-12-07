"""
Однократная миграция:
1) Расширяет users.user_code до VARCHAR(24).
2) Для существующих кодов из 5 символов добавляет префикс ПВЗ: «KH1 ABCDE».

Запуск: python migrate_user_code_prefix_format.py
"""
from __future__ import annotations

import re
import sys

import psycopg2


def _letters_from_prefix(code_prefix: str | None) -> str:
    if not code_prefix or not str(code_prefix).strip():
        return "P"
    m = re.match(r"^([A-Za-z]+)", str(code_prefix).strip())
    return m.group(1).upper() if m else "P"


# Должно совпадать с services.user_code.pvz_label_for_user_code (KH1 / SP1, не SP2).
PVZ_USER_CODE_LABEL = {1: "KH1", 2: "SP1"}


def _pvz_label(pvz_id: int | None, code_prefix: str | None) -> str:
    if pvz_id is None:
        return "NP0"
    pid = int(pvz_id)
    if pid in PVZ_USER_CODE_LABEL:
        return PVZ_USER_CODE_LABEL[pid]
    return f"{_letters_from_prefix(code_prefix)}1"


def main() -> None:
    conn = psycopg2.connect(
        host="127.0.0.1", port=5432, dbname="dropbot", user="postgres", password="522663"
    )
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT character_maximum_length
                FROM information_schema.columns
                WHERE table_name = 'users' AND column_name = 'user_code'
                """
            )
            row = cur.fetchone()
            if not row:
                print("ERROR: column users.user_code not found")
                sys.exit(1)
            max_len = row[0]
            if max_len is not None and max_len < 24:
                cur.execute(
                    "ALTER TABLE users ALTER COLUMN user_code TYPE VARCHAR(24)"
                )
                print(f"OK: user_code widened from VARCHAR({max_len}) to VARCHAR(24)")

            cur.execute(
                """
                SELECT u.user_id, u.pvz_id, u.user_code, p.code_prefix
                FROM users u
                LEFT JOIN pvz p ON p.id = u.pvz_id
                WHERE u.user_code IS NOT NULL AND LENGTH(TRIM(u.user_code)) = 5
                """
            )
            rows = cur.fetchall()
            updated = 0
            for user_id, pvz_id, old_code, code_prefix in rows:
                label = _pvz_label(
                    int(pvz_id) if pvz_id is not None else None,
                    str(code_prefix) if code_prefix is not None else None,
                )
                new_code = f"{label} {old_code.strip().upper()}"
                cur.execute(
                    "UPDATE users SET user_code = %s WHERE user_id = %s",
                    (new_code, user_id),
                )
                updated += 1

        conn.commit()
        print(f"OK: prefixed {updated} legacy 5-char codes.")
    except Exception as e:
        conn.rollback()
        print("ERROR:", e)
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
