"""
Одноразовый скрипт миграции:
- Находит pvz_id для Худжандского ПВЗ
- Переводит всех пользователей с cargo_category='cargo_more'
  на cargo_category='cargo_less' + pvz_id = найденный ID
- Также исправляет cargo_less без pvz_id (если такие есть)
"""
import asyncio
from sqlalchemy import text
from database.db import async_session


async def migrate():
    async with async_session() as session:

        # 1. Находим ID Худжандского ПВЗ
        pvz_row = (
            await session.execute(
                text("SELECT id FROM pvz WHERE code_prefix = 'KH19' LIMIT 1")
            )
        ).fetchone()

        if not pvz_row:
            print("❌ Худжандский ПВЗ с code_prefix='KH19' не найден в таблице pvz.")
            print("   Убедитесь, что таблица pvz заполнена, и запустите скрипт снова.")
            return

        pvz_id = pvz_row[0]
        print(f"✅ Найден Худжандский ПВЗ с id={pvz_id}")

        # 2. Считаем затронутых пользователей
        count_row = (
            await session.execute(
                text(
                    "SELECT COUNT(*) FROM users WHERE cargo_category = 'cargo_more'"
                )
            )
        ).scalar()
        print(f"ℹ️  Пользователей с cargo_more: {count_row}")

        # 3. Переводим cargo_more → cargo_less + pvz_id
        result = await session.execute(
            text(
                """
                UPDATE users
                SET cargo_category = 'cargo_less',
                    pvz_id = :pvz_id
                WHERE cargo_category = 'cargo_more'
                """
            ),
            {"pvz_id": pvz_id},
        )
        print(f"✅ Обновлено строк (cargo_more → cargo_less): {result.rowcount}")

        # 4. Дополнительно: cargo_less без pvz — тоже ставим pvz_19
        result2 = await session.execute(
            text(
                """
                UPDATE users
                SET pvz_id = :pvz_id
                WHERE cargo_category = 'cargo_less'
                  AND (pvz_id IS NULL)
                  AND full_name IS NOT NULL
                """
            ),
            {"pvz_id": pvz_id},
        )
        print(f"✅ Обновлено строк (cargo_less без pvz → pvz_19): {result2.rowcount}")

        await session.commit()
        print("\n🎉 Миграция завершена успешно.")


if __name__ == "__main__":
    asyncio.run(migrate())
