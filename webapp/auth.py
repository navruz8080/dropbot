"""
Валидация Telegram Mini App initData.
Документация: https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""
import hashlib
import hmac
import json
import time
from typing import Optional
from urllib.parse import unquote, parse_qsl

from fastapi import HTTPException, Header
from pydantic import BaseModel

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
INIT_DATA_MAX_AGE = 86400  # 24 часа
# Общий тестовый пользователь только если явно включён. В проде пустой initData
# нельзя подменять одним id — иначе все видят чужой профиль.
ALLOW_DEV_AUTH = os.getenv("DROP_DEV_AUTH", "").strip() == "1"


class TelegramUser(BaseModel):
    id: int
    first_name: str
    last_name: Optional[str] = None
    username: Optional[str] = None
    language_code: Optional[str] = None
    photo_url: Optional[str] = None


_DEV_USER = TelegramUser(id=123456789, first_name="Test", username="testuser")


def _validate_init_data(init_data: str, bot_token: str, max_age: int = INIT_DATA_MAX_AGE) -> dict:
    """
    Проверяет подпись initData от Telegram.
    Возвращает распарсенные данные или бросает исключение.
    """
    parsed = dict(parse_qsl(unquote(init_data), keep_blank_values=True))

    received_hash = parsed.pop("hash", None)
    if not received_hash:
        raise HTTPException(status_code=401, detail="Missing hash in initData")

    # Проверяем возраст данных
    auth_date = parsed.get("auth_date")
    if auth_date:
        age = int(time.time()) - int(auth_date)
        if age > max_age:
            raise HTTPException(status_code=401, detail="initData expired")

    # Строка для проверки: отсортированные пары key=value через \n
    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(parsed.items())
    )

    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(expected_hash, received_hash):
        raise HTTPException(status_code=401, detail="Invalid initData signature")

    return parsed


def get_current_user(x_init_data: Optional[str] = Header(None, alias="X-Init-Data")) -> TelegramUser:
    """
    FastAPI dependency — извлекает и валидирует пользователя из заголовка X-Init-Data.
    """
    if not x_init_data or x_init_data == "dev_mode":
        if ALLOW_DEV_AUTH:
            return _DEV_USER
        raise HTTPException(status_code=401, detail="Откройте приложение через Telegram")
    if not BOT_TOKEN:
        raise HTTPException(status_code=503, detail="Сервер не настроен")

    parsed = _validate_init_data(x_init_data, BOT_TOKEN)

    user_json = parsed.get("user")
    if not user_json:
        raise HTTPException(status_code=401, detail="No user in initData")

    user_data = json.loads(user_json)
    return TelegramUser(**user_data)


def get_current_user_dev(x_init_data: Optional[str] = Header(None, alias="X-Init-Data")) -> TelegramUser:
    """Совместимость: тот же вход, без подмены чужим профилем."""
    return get_current_user(x_init_data)
