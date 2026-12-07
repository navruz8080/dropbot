# services/bonuses.py

import asyncio
from typing import TYPE_CHECKING, Dict, Any

from services.users import process_bonus_payments

if TYPE_CHECKING:
    from aiogram import Bot


async def start_bonus_check_loop(bot: 'Bot', translations: Dict[str, Dict[str, Any]], interval_minutes: int = 60):
    """
    Цикл: старые начисления по заказам + напоминания и сгорание бонусных кг.
    """
    # Как было: interval_minutes * 15 → при 60 это раз в 15 минут.
    interval_seconds = interval_minutes * 15

    print(f"🔄 Бонусный цикл запущен. Интервал проверки: {interval_minutes} минут.")

    while True:
        try:
            await process_bonus_payments(bot, translations)
        except Exception as e:
            print(f"❌ Непредвиденная ошибка в бонусном цикле: {e}")

        try:
            from services.bonus_lots import process_bonus_lifecycle

            result = await process_bonus_lifecycle()
            if result["reminded"] or result["expired"]:
                print(
                    f"⏳ Бонусы: напомнили {result['remind_users']} чел. "
                    f"({result['reminded']} лотов), сгорело у {result['expire_users']} "
                    f"({result['expired']} лотов)."
                )
        except Exception as e:
            print(f"❌ Ошибка срока жизни бонусов: {e}")

        await asyncio.sleep(interval_seconds)
