"""
address_formatter.py — формирует адресный блок для пользователя.

Новые пользователи (user_code задан):
    recipient = "<код с префиксом ПВЗ>"  → например: KH1 HG87W, SP1 XK9P2

Старые пользователи (user_code = NULL):
    recipient = "C-87 /KH19/Имя/Тел." → прежний формат
"""
from services.users import get_user_profile
from database.db import async_session
from sqlalchemy import text
from typing import Dict

# Пробелы между именем, телефоном и адресом — так автозаполнение Pinduoduo
# на Android работало до смены на запятые. Запятые и подписи на Samsung не распознались.
WAREHOUSE_NAME = "阿吉买买提·买买提"
WAREHOUSE_PHONE = "15268669189"
WAREHOUSE_STREET = "浙江省金华市义乌市福田街道长春七街52号1楼"


def format_pdd_clipboard(name: str, phone: str, street: str) -> str:
    """Имя телефон улица — через пробел, как раньше на Android."""
    return f"{name} {phone} {street}"


WAREHOUSE_ONELINE = format_pdd_clipboard(WAREHOUSE_NAME, WAREHOUSE_PHONE, WAREHOUSE_STREET)

WAREHOUSE = (
    f"{WAREHOUSE_NAME}\n"
    f"{WAREHOUSE_PHONE}\n"
    f"{WAREHOUSE_STREET}"
)

PVZ_CODE_MAP: Dict[int, str] = {
    1: "KH19",
    2: "SP1",
}


async def _pvz_code(pvz_id) -> str:
    if not pvz_id:
        return "PVZ"

    try:
        pid = int(pvz_id)
    except (TypeError, ValueError):
        return "PVZ"

    if pid in PVZ_CODE_MAP:
        return PVZ_CODE_MAP[pid]

    async with async_session() as session:
        code_prefix = (
            await session.execute(
                text("SELECT code_prefix FROM pvz WHERE id = :pvz_id"),
                {"pvz_id": pid},
            )
        ).scalar_one_or_none()

    return str(code_prefix).strip() if code_prefix else f"PVZ{pid}"


async def get_user_address_info(user_id: int) -> Dict[str, str]:
    """
    Возвращает словарь с адресными данными пользователя.

    Ключи:
        pvz_code      — короткий код ПВЗ (KH19, SP1 …)
        user_code     — уникальный код с префиксом ПВЗ (или None)
        user_data     — строка получателя (код или старый формат)
        combined_data — адрес склада в формате Pinduoduo + код получателя
    """
    profile = await get_user_profile(user_id)

    full_name = profile.get("full_name",    "ФИО не указано") if profile else "ФИО не указано"
    phone     = profile.get("phone_number", "Тел. не указан") if profile else "Тел. не указан"
    pvz_id    = profile.get("pvz_id")                         if profile else None
    user_code = profile.get("user_code")                      if profile else None

    pvz_code = await _pvz_code(pvz_id)

    if user_code:
        user_data = user_code
    else:
        user_data = f"C-87 /{pvz_code}/{full_name}/{phone}"

    combined_data = f"{WAREHOUSE_ONELINE} {user_data}"

    return {
        "pvz_code":      pvz_code,
        "user_code":     user_code,
        "user_data":     user_data,
        "combined_data": combined_data,
    }


def format_address(mp: str, os: str, address_data: Dict[str, str]) -> list[str]:
    """
    Оставлена для обратной совместимости.
    Вызывается из старых мест кода, если вдруг остались.
    """
    user_data    = address_data["user_data"]
    combined     = address_data["combined_data"]

    if os == "android":
        return [f"```\n{combined}\n```"]

    return [
        f"📦 Адрес склада:\n```\n{WAREHOUSE_ONELINE}\n```",
        f"👤 Данные получателя:\n```\n{user_data}\n```",
    ]
