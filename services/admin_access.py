"""
Единая проверка прав администратора бота (handlers/admin + menu/start).
"""
import os

_ADMINS: set[int] = {317295540, 7924880118, 860380248, 8776557155}
for _aid in os.getenv("ADMIN_TELEGRAM_IDS", "").replace(" ", "").split(","):
    if _aid.isdigit():
        _ADMINS.add(int(_aid))

_ADMIN_USERNAMES = frozenset({"droptj_support"})


def grant_bot_admin(user_id: int) -> None:
    """Оператор двери ПВЗ — тот же полный админ, что и остальные."""
    _ADMINS.add(int(user_id))


def bot_admin_ids() -> frozenset[int]:
    """Текущий набор ID админов (включая тех, кто зашёл по username)."""
    return frozenset(_ADMINS)


def is_bot_admin(user) -> bool:
    """По ID из списка / ADMIN_TELEGRAM_IDS или по username."""
    if user.id in _ADMINS:
        return True
    username = (user.username or "").lower()
    if username in _ADMIN_USERNAMES:
        _ADMINS.add(user.id)
        return True
    return False
