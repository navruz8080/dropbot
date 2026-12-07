"""Тестовые карточки статусов. Только согласованные Telegram id."""
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from services.parcel_widget import (
    AT_PVZ,
    IU,
    NO_PACKAGES,
    PILOT_USER_IDS,
    READY,
    TRANSIT,
    send_parcel_widget,
    send_preview,
)
from services.invite_widget import send_invite_notice
from services.links_widget import send_links_notice
from services.review_widget import PREVIEW_COUNT, send_review_notice

parcel_widget_router = Router()

_PREVIEWS = {"iu": IU, "road": TRANSIT, "pvz": AT_PVZ, "ready": READY}


@parcel_widget_router.message(Command("card", "iu", "road", "pvz", "ready", "got", "invite", "links"))
async def parcel_card_command(message: Message):
    if not message.from_user or message.from_user.id not in PILOT_USER_IDS:
        return
    command = (message.text or "").split()[0].lstrip("/").split("@")[0].lower()
    status = _PREVIEWS.get(command)
    if command == "got":
        ok, err = await send_review_notice(message.from_user.id, PREVIEW_COUNT)
    elif command == "invite":
        ok, err = await send_invite_notice(message.from_user.id)
    elif command == "links":
        ok, err = await send_links_notice(message.from_user.id)
    elif status:
        ok, err = await send_preview(message.from_user.id, status)
    else:
        ok, err = await send_parcel_widget(message.from_user.id)
    if ok:
        return
    if err == NO_PACKAGES:
        await message.answer(
            "Сейчас нет посылок в пути. Карточки: /iu /road /pvz /ready /got /invite /links"
        )
        return
    await message.answer(f"Карточка не отправилась: {err}")
