import asyncio
from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup


async def safe_send_message(
    bot: Bot,
    chat_id: int,
    text: str,
    parse_mode: Optional[str] = None,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
    max_retries: int = 5,
) -> bool:
    """
    Безопасная отправка сообщения с обработкой RetryAfter.
    """
    for attempt in range(max_retries):
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
            )
            return True
        except TelegramRetryAfter as e:
            await asyncio.sleep(max(float(e.retry_after), 0.5))
        except Exception:
            # Ошибка пользователя/чата/прав доступа — дальше ретраить чаще всего бессмысленно.
            if attempt >= 1:
                return False
            await asyncio.sleep(0.2)
    return False


async def safe_send_media(
    bot: Bot,
    chat_id: int,
    media_type: str,
    file_id: str,
    caption: Optional[str] = None,
    parse_mode: Optional[str] = None,
    reply_markup: Optional[InlineKeyboardMarkup] = None,
    max_retries: int = 5,
) -> bool:
    """
    Безопасная отправка фото/видео/документа с обработкой RetryAfter.
    """
    for attempt in range(max_retries):
        try:
            if media_type == "photo":
                await bot.send_photo(chat_id=chat_id, photo=file_id, caption=caption, parse_mode=parse_mode, reply_markup=reply_markup)
            elif media_type == "video":
                await bot.send_video(chat_id=chat_id, video=file_id, caption=caption, parse_mode=parse_mode, reply_markup=reply_markup)
            elif media_type == "document":
                await bot.send_document(chat_id=chat_id, document=file_id, caption=caption, parse_mode=parse_mode, reply_markup=reply_markup)
            else:
                return False
            return True
        except TelegramRetryAfter as e:
            await asyncio.sleep(max(float(e.retry_after), 0.5))
        except Exception:
            if attempt >= 1:
                return False
            await asyncio.sleep(0.2)
    return False
