"""
Хэндлеры раздела "Конкурс".

Точки входа (callback_data / FSM):
  menu_giveaway          — показать информацию о конкурсе
  giveaway_enter         — нажать "Участвовать"
  giveaway_my_chances    — кнопка "📊 Мои шансы"
  GiveawayStates.waiting_instagram — ввод Instagram-username
"""

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from services.users import get_user_language as user_lang
from services.giveaway import (
    TICKET_THRESHOLDS,
    calc_tickets,
    next_threshold,
    get_referral_count,
    is_participant,
    add_participant,
    get_participant_instagram,
    auto_enroll_referral_participant,
    auto_enroll_all_referrers,
    ensure_giveaway_table,
    is_giveaway_closed,
    GIVEAWAY_INSTAGRAM_URL,
)

giveaway_router = Router()


# ---------------------------------------------------------------------------
# FSM
# ---------------------------------------------------------------------------

class GiveawayStates(StatesGroup):
    waiting_instagram = State()


def _giveaway_closed_text(lang: str) -> str:
    if lang == "tj":
        return (
            "🏁 <b>Мусобиқа анҷом ёфт</b>\n\n"
            "Натиҷаҳои расмӣ дар Instagram-и мо нашр шудаанд.\n"
            f"👉 <a href=\"{GIVEAWAY_INSTAGRAM_URL}\">@droptjk</a>"
        )
    if lang == "uz":
        return (
            "🏁 <b>Konkurs yakunlandi</b>\n\n"
            "Rasmiy natijalar Instagram sahifamizda e'lon qilindi.\n"
            f"👉 <a href=\"{GIVEAWAY_INSTAGRAM_URL}\">@droptjk</a>"
        )
    return (
        "🏁 <b>Конкурс завершён</b>\n\n"
        "Официальные итоги опубликованы в нашем Instagram.\n"
        f"👉 <a href=\"{GIVEAWAY_INSTAGRAM_URL}\">@droptjk</a>"
    )


def _giveaway_closed_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📣 Итоги в Instagram", url=GIVEAWAY_INSTAGRAM_URL)],
            [InlineKeyboardButton(text="🏠 Меню", callback_data="menu")],
        ]
    )


# ---------------------------------------------------------------------------
# Вспомогательные клавиатуры
# ---------------------------------------------------------------------------

def _giveaway_main_kb(lang: str, already_in: bool) -> InlineKeyboardMarkup:
    if already_in:
        participate_btn = InlineKeyboardButton(
            text="✅ Вы уже участвуете", callback_data="giveaway_already"
        )
    else:
        participate_btn = InlineKeyboardButton(
            text="🎉 Участвовать", callback_data="giveaway_enter"
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [participate_btn],
            [InlineKeyboardButton(text="📊 Мои шансы", callback_data="giveaway_my_chances")],
            [InlineKeyboardButton(text="🏠 Меню", callback_data="menu")],
        ]
    )


def _cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data="menu_giveaway")],
        ]
    )


# ---------------------------------------------------------------------------
# Инициализация таблицы при старте приложения (вызывается из bot.py)
# ---------------------------------------------------------------------------

async def init_giveaway() -> None:
    await ensure_giveaway_table()
    # Бэкофилл: в день конкурса автоматически добираем всех рефереров
    # (кто пригласил >= 1 пользователя), даже если они не нажали кнопку.
    await auto_enroll_all_referrers(min_referrals=1)


# ---------------------------------------------------------------------------
# /giveaway — альтернативная команда (удобно для тестов)
# ---------------------------------------------------------------------------

@giveaway_router.message(F.text == "/giveaway")
async def cmd_giveaway(message: Message, state: FSMContext) -> None:
    await state.clear()
    lang = await user_lang(message.from_user.id)
    if is_giveaway_closed():
        await message.answer(
            _giveaway_closed_text(lang),
            parse_mode="HTML",
            reply_markup=_giveaway_closed_kb(),
        )
        return
    already_in = await is_participant(message.from_user.id)
    await message.answer(
        _giveaway_text(lang),
        parse_mode="HTML",
        reply_markup=_giveaway_main_kb(lang, already_in),
    )


# ---------------------------------------------------------------------------
# Callback: показать раздел конкурса (из главного меню)
# ---------------------------------------------------------------------------

@giveaway_router.callback_query(F.data == "menu_giveaway")
async def cb_menu_giveaway(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    lang = await user_lang(callback.from_user.id)
    if is_giveaway_closed():
        await callback.answer()
        try:
            await callback.message.edit_text(
                _giveaway_closed_text(lang),
                parse_mode="HTML",
                reply_markup=_giveaway_closed_kb(),
            )
        except Exception:
            await callback.message.answer(
                _giveaway_closed_text(lang),
                parse_mode="HTML",
                reply_markup=_giveaway_closed_kb(),
            )
        return
    uid = callback.from_user.id

    already_in = await is_participant(uid)
    # Автоматически добавляем тех, кто пригласил хотя бы 1 друга
    if (not already_in) and (await get_referral_count(uid)) >= 1:
        try:
            await auto_enroll_referral_participant(uid, min_referrals=1)
            already_in = True
        except Exception:
            pass
    try:
        await callback.message.edit_text(
            _giveaway_text(lang),
            parse_mode="HTML",
            reply_markup=_giveaway_main_kb(lang, already_in),
        )
    except Exception:
        await callback.message.answer(
            _giveaway_text(lang),
            parse_mode="HTML",
            reply_markup=_giveaway_main_kb(lang, already_in),
        )
    await callback.answer()


# ---------------------------------------------------------------------------
# Callback: "Участвовать"
# ---------------------------------------------------------------------------

@giveaway_router.callback_query(F.data == "giveaway_enter")
async def cb_giveaway_enter(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await user_lang(callback.from_user.id)
    if is_giveaway_closed():
        await callback.answer("Конкурс завершён. Итоги в Instagram @droptjk", show_alert=True)
        return
    uid = callback.from_user.id

    # Уже участвует?
    if await is_participant(uid):
        ig = await get_participant_instagram(uid)
        await callback.answer("Вы уже зарегистрированы в конкурсе ✅", show_alert=True)
        try:
            await callback.message.edit_text(
                _giveaway_text(lang),
                parse_mode="HTML",
                reply_markup=_giveaway_main_kb(lang, True),
            )
        except Exception:
            pass
        return

    ref_count = await get_referral_count(uid)
    if ref_count < 1:
        await callback.answer(
            "😔 Нужно пригласить хотя бы 1 друга!\n\n"
            "Поделись реферальной ссылкой из раздела 🎁 Бонусы.",
            show_alert=True,
        )
        return

    # Переходим в FSM — запрашиваем Instagram
    await state.set_state(GiveawayStates.waiting_instagram)
    await callback.answer()
    try:
        await callback.message.edit_text(
            "📸 <b>Укажи свой Instagram</b>\n\n"
            "Отправь username <b>без символа @</b>\n"
            "(например: <code>drop_user</code>)",
            parse_mode="HTML",
            reply_markup=_cancel_kb(),
        )
    except Exception:
        await callback.message.answer(
            "📸 Отправь свой Instagram username без @:",
            reply_markup=_cancel_kb(),
        )


# ---------------------------------------------------------------------------
# Callback: "Уже участвую" — просто информация
# ---------------------------------------------------------------------------

@giveaway_router.callback_query(F.data == "giveaway_already")
async def cb_giveaway_already(callback: CallbackQuery) -> None:
    uid = callback.from_user.id
    ig = await get_participant_instagram(uid)
    ref_count = await get_referral_count(uid)
    tickets = calc_tickets(ref_count)
    ig_text = f"@{ig}" if ig else "Instagram не указан"
    await callback.answer(
        f"✅ Вы участвуете\n{ig_text}\n🎟 Билетов: {tickets}",
        show_alert=True,
    )


# ---------------------------------------------------------------------------
# FSM: обработка Instagram username
# ---------------------------------------------------------------------------

@giveaway_router.message(GiveawayStates.waiting_instagram)
async def process_instagram(message: Message, state: FSMContext) -> None:
    lang = await user_lang(message.from_user.id)
    if is_giveaway_closed():
        await state.clear()
        await message.answer(
            _giveaway_closed_text(lang),
            parse_mode="HTML",
            reply_markup=_giveaway_closed_kb(),
        )
        return
    uid = message.from_user.id
    raw = (message.text or "").strip().lstrip("@")

    if not raw or len(raw) < 2 or " " in raw:
        await message.answer(
            "⚠️ Неверный формат. Отправь username без @ и без пробелов.\n"
            "(например: <code>drop_user</code>)",
            parse_mode="HTML",
            reply_markup=_cancel_kb(),
        )
        return

    ref_count = await get_referral_count(uid)
    added = await add_participant(uid, raw)

    if not added:
        await state.clear()
        await message.answer(
            "ℹ️ Вы уже зарегистрированы в конкурсе.",
            reply_markup=_giveaway_main_kb(lang, True),
        )
        return

    await state.clear()
    tickets = calc_tickets(ref_count)
    nxt = next_threshold(ref_count)
    extra = f"\nДо следующего билета: ещё <b>{nxt - ref_count}</b> реф." if nxt else "\n🏆 Вы на максимальном уровне!"

    await message.answer(
        f"🎉 <b>Вы в конкурсе!</b>\n\n"
        f"Instagram: <code>@{raw}</code>\n"
        f"Рефералов: <b>{ref_count}</b>\n"
        f"Билетов: <b>{tickets} 🎟</b>"
        f"{extra}",
        parse_mode="HTML",
        reply_markup=_giveaway_main_kb(lang, True),
    )


# ---------------------------------------------------------------------------
# Callback: "📊 Мои шансы"
# ---------------------------------------------------------------------------

@giveaway_router.callback_query(F.data == "giveaway_my_chances")
async def cb_my_chances(callback: CallbackQuery) -> None:
    lang = await user_lang(callback.from_user.id)
    if is_giveaway_closed():
        await callback.answer("Конкурс завершён", show_alert=True)
        try:
            await callback.message.edit_text(
                _giveaway_closed_text(lang),
                parse_mode="HTML",
                reply_markup=_giveaway_closed_kb(),
            )
        except Exception:
            await callback.message.answer(
                _giveaway_closed_text(lang),
                parse_mode="HTML",
                reply_markup=_giveaway_closed_kb(),
            )
        return
    uid = callback.from_user.id
    ref_count = await get_referral_count(uid)
    tickets = calc_tickets(ref_count)
    nxt = next_threshold(ref_count)

    if nxt:
        till_next = nxt - ref_count
        next_line = f"До следующего билета осталось <b>{till_next}</b> 👥"
    else:
        next_line = "🏆 Максимум достигнут — все билеты получены!"

    already_in = await is_participant(uid)

    text = (
        f"📊 <b>Мои шансы</b>\n\n"
        f"У тебя <b>{tickets}</b> билетов 🎟\n"
        f"Ты пригласил <b>{ref_count}</b> друзей\n"
        f"{next_line}"
    )

    await callback.answer(
        f"🎟 Билетов: {tickets}  👥 Друзей: {ref_count}\n{next_line}",
        show_alert=True,
    )
    try:
        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=_giveaway_main_kb(lang, already_in),
        )
    except Exception:
        await callback.message.answer(text, parse_mode="HTML",
                                      reply_markup=_giveaway_main_kb(lang, already_in))


# ---------------------------------------------------------------------------
# Вспомогательный текст раздела конкурса
# ---------------------------------------------------------------------------

def _giveaway_text(lang: str) -> str:
    if lang == "tj":
        return (
            "🌸 <b>Мусобиқаи Навруз аз Drop Logistics!</b>\n"
            "⏳ Мӯҳлат: <b>7 рӯз</b>\n\n"

            "📋 <b>Шартҳои иштирок:</b>\n"
            "1️⃣ Ба Instagram-и мо обуна шавед: <a href=\"https://instagram.com/droptjk\">@droptjk</a>\n"
            "2️⃣ Дар боти мо дар TG сабтном шавед\n"
            "3️⃣ Ҳадди аққал 1 дӯстро тавассути истиноди рефералӣ аз бахши <b>🎁 Бонусҳо</b> дар менюи асосӣ даъват кунед\n"
            "4️⃣ Паёми мусобиқаро дар Stories-и худ нишон диҳед\n"
            "5️⃣ «Иштирок кардан»-ро пахш кунед ва Instagram-атонро ворид кунед\n\n"

            "🎟 <b>Чиптаҳо:</b>\n"
            "Билеты начисляются по порогам приглашений.\n"
            "Чем больше друзей — тем выше шанс выиграть.\n\n"

            "🏆 <b>Мукофотҳо:</b>\n"
            "🥇 1 ҷой — интиқоли ройгон <b>15 кг</b> аз Чин\n"
            "🥈 2 ҷой — интиқоли ройгон <b>10 кг</b> аз Чин\n"
            "🥉 3 ҷой — интиқоли ройгон <b>5 кг</b> аз Чин\n\n"

            "⭐️ Иштирокчие, ки аз ҳама зиёд дӯст даъват кардааст, "
            "<b>5 кг бонус</b> мегирад!\n\n"

            "Барои иштирок тугмаи зеринро пахш кунед 👇"
        )
    if lang == "uz":
        return (
            "🌸 <b>Drop Logistics'dan Navro'z Kontursi!</b>\n"
            "⏳ Muddat: <b>7 kun</b>\n\n"

            "📋 <b>Qatnashish shartlari:</b>\n"
            "1️⃣ Instagramimizga obuna bo'ling: <a href=\"https://instagram.com/droptjk\">@droptjk</a>\n"
            "2️⃣ TG botimizda ro'yxatdan o'ting\n"
            "3️⃣ Asosiy menyudagi <b>🎁 Bonuslar</b> bo'limidagi referal havola orqali kamida 1 ta do'st taklif qiling\n"
            "4️⃣ Konkurs postini o'z Storiesida repost qiling\n"
            "5️⃣ «Qatnashish» tugmasini bosib, Instagram'ingizni kiriting\n\n"

            "🎟 <b>Chiptalar:</b>\n"
            "Билеты начисляются по порогам приглашений.\n"
            "Чем больше друзей — тем выше шанс выиграть.\n\n"

            "🏆 <b>Mukofotlar:</b>\n"
            "🥇 1-o'rin — Xitoydan <b>15 kg</b> bepul yetkazib berish\n"
            "🥈 2-o'rin — Xitoydan <b>10 kg</b> bepul yetkazib berish\n"
            "🥉 3-o'rin — Xitoydan <b>5 kg</b> bepul yetkazib berish\n\n"

            "⭐️ Eng ko'p do'st taklif qilgan ishtirokchi "
            "<b>5 kg bonus</b> oladi!\n\n"

            "Qatnashish uchun quyidagi tugmani bosing 👇"
        )
    # ru (default)
    return (
        "🌸 <b>Конкурс в честь Навруза от Drop Logistics!</b>\n"
        "⏳ Длительность: <b>7 дней</b>\n\n"

        "📋 <b>Условия участия:</b>\n"
        "1️⃣ Подпишись на наш Instagram: <a href=\"https://instagram.com/droptjk\">@droptjk</a>\n"
        "2️⃣ Зарегистрируйся в нашем боте в TG\n"
        "3️⃣ Пригласи минимум 1 друга по реферальной ссылке из раздела <b>🎁 Бонусы</b> в главном меню\n"
        "4️⃣ Отметь пост с конкурсом у себя в Сторис\n"
        "5️⃣ Нажми «Участвовать» и введи свой Instagram\n\n"

        "🎟 <b>Шансы:</b>\n"
        "Билеты начисляются по порогам приглашений.\n"
        "Чем больше друзей — тем выше шанс выиграть.\n\n"

        "🏆 <b>Призы:</b>\n"
        "🥇 1 место — бесплатная доставка из Китая <b>15 кг</b>\n"
        "🥈 2 место — бесплатная доставка из Китая <b>10 кг</b>\n"
        "🥉 3 место — бесплатная доставка из Китая <b>5 кг</b>\n\n"

        "⭐️ Пользователь, пригласивший больше всего друзей, "
        "гарантированно получает <b>5 кг бонусов</b>!\n\n"

        "Нажми кнопку ниже, чтобы участвовать 👇"
    )
