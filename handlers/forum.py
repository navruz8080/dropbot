"""Закрепить в теме супергруппы кнопку Mini App (или только чат)."""
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from services.admin_access import is_bot_admin
from services.forum_miniapp import (
    match_section,
    section_by_code,
    mini_app_url,
    SECTIONS,
    CHAT_ONLY,
)

forum_router = Router()


async def _allowed(message: Message, bot: Bot) -> bool:
    user = message.from_user
    if not user:
        return False
    if is_bot_admin(user):
        return True
    try:
        member = await bot.get_chat_member(message.chat.id, user.id)
        return member.status in ("creator", "administrator")
    except Exception:
        return False


def _thread_id(message: Message) -> int | None:
    if message.message_thread_id:
        return int(message.message_thread_id)
    return None


def _kb_app(startapp: str, button: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=button, url=mini_app_url(startapp))]]
    )


def _kb_picker() -> InlineKeyboardMarkup:
    rows = []
    for item in SECTIONS:
        if item["code"] == "none" or not item.get("picker"):
            continue
        rows.append([
            InlineKeyboardButton(
                text=item["picker"],
                callback_data=f"fp:{item['code']}",
            )
        ])
    for item in CHAT_ONLY:
        rows.append([
            InlineKeyboardButton(
                text=item["picker"],
                callback_data=f"fp:{item['code']}",
            )
        ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _pin_in_topic(bot: Bot, chat_id: int, thread_id: int | None, text: str, markup=None) -> bool:
    kwargs = {}
    if thread_id:
        kwargs["message_thread_id"] = thread_id
    sent = await bot.send_message(chat_id, text, reply_markup=markup, **kwargs)
    try:
        await bot.pin_chat_message(chat_id, sent.message_id, disable_notification=True)
        return True
    except Exception:
        return False


async def _apply_match(bot: Bot, chat_id: int, thread_id: int | None, kind: str, item: dict) -> bool:
    if kind == "app":
        return await _pin_in_topic(
            bot,
            chat_id,
            thread_id,
            item["pin"],
            _kb_app(item["startapp"], item["button"]),
        )
    return await _pin_in_topic(bot, chat_id, thread_id, item["pin"], None)


def _done_text(pinned: bool) -> str:
    if pinned:
        return "Готово — сообщение закреплено в этой теме."
    return (
        "Сообщение отправлено, но закрепить не удалось. "
        "Дайте боту право «Закреплять сообщения» и закрепите вручную."
    )


@forum_router.message(Command("app", "forum_pin"))
async def forum_pin_cmd(message: Message, bot: Bot):
    if message.chat.type not in ("group", "supergroup"):
        await message.answer("Команду нужно отправить в теме супергруппы.")
        return
    if not await _allowed(message, bot):
        return

    thread_id = _thread_id(message)
    raw = (message.text or "")
    parts = raw.split(maxsplit=1)
    hint = parts[1].strip() if len(parts) > 1 else ""

    title = hint
    if not title and message.reply_to_message and message.reply_to_message.forum_topic_created:
        title = message.reply_to_message.forum_topic_created.name

    kind, item = match_section(title) if title else (None, None)
    if kind and item:
        pinned = await _apply_match(bot, message.chat.id, thread_id, kind, item)
        await message.answer(_done_text(pinned))
        return

    await message.answer(
        "Выберите, какая это тема — поставлю кнопку Mini App или оставлю только чат.",
        reply_markup=_kb_picker(),
    )


@forum_router.callback_query(F.data.startswith("fp:"))
async def forum_pin_pick(callback: CallbackQuery, bot: Bot):
    user = callback.from_user
    if not user or not callback.message:
        await callback.answer()
        return
    if not is_bot_admin(user):
        try:
            member = await bot.get_chat_member(callback.message.chat.id, user.id)
            if member.status not in ("creator", "administrator"):
                await callback.answer("Только админ", show_alert=True)
                return
        except Exception:
            await callback.answer()
            return

    code = (callback.data or "").split(":", 1)[-1]
    kind, item = section_by_code(code)
    if not kind or not item:
        await callback.answer("Неизвестно")
        return

    thread_id = callback.message.message_thread_id
    pinned = await _apply_match(bot, callback.message.chat.id, thread_id, kind, item)
    try:
        await callback.message.edit_text(_done_text(pinned))
    except Exception:
        pass
    await callback.answer()


@forum_router.message(F.forum_topic_created)
async def forum_topic_created(message: Message, bot: Bot):
    """Новая тема: если имя совпадает с разделом Mini App — сразу кнопка."""
    created = message.forum_topic_created
    if not created:
        return
    kind, item = match_section(created.name)
    if not kind or not item:
        return
    thread_id = message.message_thread_id
    await _apply_match(bot, message.chat.id, thread_id, kind, item)
