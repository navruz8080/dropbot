from aiogram import Router, Bot
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext

from services.users import (
    get_or_create_user,
    set_referrer_id,
)
from services.banned_users import BAN_MESSAGE, is_user_banned

start_router = Router()


@start_router.message(CommandStart())
async def start_command(message: Message, command: CommandStart, state: FSMContext, bot: Bot):
    user_id = message.from_user.id
    await state.clear()
    if await is_user_banned(user_id):
        await message.answer(BAN_MESSAGE)
        return
    await get_or_create_user(user_id, message.from_user.username)

    if command.args:
        referrer_id_str = command.args
        if referrer_id_str.startswith("ref"):
            try:
                referrer_id = int(referrer_id_str[3:])
                if referrer_id != user_id:
                    await set_referrer_id(user_id, referrer_id)
            except ValueError:
                pass

    from handlers.menu import cmd_menu
    await cmd_menu(message, state, bot)
