from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.enums.parse_mode import ParseMode
from aiogram.fsm.context import FSMContext

from states.delivery import DeliveryOrder
from services.translations import translations

# services
from services.users import (
    user_lang,
    get_referrer_id,
    get_user_info,
    get_bonus_kilograms,
    calculate_max_debit_limit,
    debit_bonus_kilograms,
    get_user_language
)

from services.orders import save_new_order_data

# keyboards
from keyboards import get_contact_keyboard
from keyboards.inline import (
    get_menu_inline_keyboard, 
    get_back_and_menu_inline_keyboard, 
    # get_comment_skip_keyboard, # УДАЛЕНО: Больше не нужно
    get_confirm_dimensions_inline_keyboard,
    get_bonus_debit_keyboard,
    # ❗ ИСПРАВЛЕНО: Заменяем старый импорт клавиатуры подтверждения на новую
    get_confirm_order_keyboard_with_manager, 
    get_main_menu_inline_keyboard
)

order_router = Router()

MANAGER_CHAT_ID = -1002974305373


# --------------------------
# Safe utils
# --------------------------
def safe_float(value, default=0.0):
    try:
        if value is None:
            return default
        return float(str(value).replace(",", "."))
    except:
        return default


def escape_md(text):
    return str(text).replace("*", "\\*").replace("_", "\\_").replace("[", "\\[").replace("]", "\\]")


# --------------------------
# 1) Старт оформления заказа (ПОСЛЕ РАСЧЁТА)
# --------------------------
# ... (Оставляем как было, он переводит в DeliveryOrder.confirm_dimensions)


# --------------------------
# 2) Подтверждение габаритов
# --------------------------
@order_router.callback_query(F.data.in_({"confirm_dims"}), DeliveryOrder.confirm_dimensions)
async def confirm_dims_continue(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    # Проверяем профиль
    profile = await get_user_info(user_id)
    if not profile or not profile.get("full_name") or not profile.get("phone_number"):
        await callback.message.edit_text(
            translations["messages"][lang]["prompt_full_name"],
            reply_markup=get_menu_inline_keyboard(lang)
        )
        await state.set_state(DeliveryOrder.waiting_for_name)
        return

    # Уже есть профиль: движемся дальше
    await state.update_data(
        full_name=profile["full_name"],
        phone_number=profile["phone_number"],
        comment="" # 🛠️ ФИКС: Устанавливаем пустой комментарий, так как шаг пропущен
    )

    # 🛠️ ПЕРЕНАПРАВЛЕНИЕ: Пропускаем шаг комментария, переходим сразу к бонусам
    await check_bonus_and_proceed(callback.message, state, lang)

    
# --------------------------
# 3) Имя
# --------------------------
@order_router.message(DeliveryOrder.waiting_for_name)
async def reg_name(message: Message, state: FSMContext):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)

    name = (message.text or "").strip()
    if len(name) < 3:
        return await message.answer(translations["messages"][lang]["error_invalid_name"])

    await state.update_data(full_name=name)

    await message.answer(
        translations["messages"][lang]["prompt_phone"],
        reply_markup=get_contact_keyboard(lang)
    )
    await state.set_state(DeliveryOrder.waiting_for_phone)


# --------------------------
# 4) Телефон — КНОПКА
# --------------------------
@order_router.message(DeliveryOrder.waiting_for_phone, F.contact)
async def reg_phone_contact(message: Message, state: FSMContext):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)

    phone = message.contact.phone_number

    # Убираем кнопку
    await message.answer(translations["messages"][lang]["phone_saved"], reply_markup=ReplyKeyboardRemove())
    await state.update_data(phone_number=phone, comment="") # 🛠️ ФИКС: Устанавливаем пустой комментарий

    # 🛠️ ПЕРЕНАПРАВЛЕНИЕ: Пропускаем шаг комментария, переходим сразу к бонусам
    await check_bonus_and_proceed(message, state, lang)


# --------------------------
# 4b) Телефон — вручную
# --------------------------
@order_router.message(DeliveryOrder.waiting_for_phone)
async def reg_phone_manual(message: Message, state: FSMContext):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)

    phone = (message.text or "").replace(" ", "")
    if len(phone) < 7:
        return await message.answer(translations["messages"][lang]["error_invalid_phone"])

    await message.answer(translations["messages"][lang]["phone_saved"], reply_markup=ReplyKeyboardRemove())
    await state.update_data(phone_number=phone, comment="") # 🛠️ ФИКС: Устанавливаем пустой комментарий

    # 🛠️ ПЕРЕНАПРАВЛЕНИЕ: Пропускаем шаг комментария, переходим сразу к бонусам
    await check_bonus_and_proceed(message, state, lang)


# --------------------------
# 5) НОВАЯ ФУНКЦИЯ: Проверка бонусов и переход к подтверждению
# (Заменяет логику шага комментария)
# --------------------------
async def check_bonus_and_proceed(event_message: Message, state: FSMContext, lang: str):
    user_id = event_message.from_user.id
    data = await state.get_data()

    total_weight = safe_float(data.get("total_weight"))
    total_volume = safe_float(data.get("total_volume"))
    price = safe_float(data.get("calculated_price"))
    dims = data.get("dimensions", "N/A")
    route = data.get("route_name", "N/A")

    # Строка заказа
    summary = translations["messages"][lang]["order_summary"].format(
        route=route,
        dimensions=dims,
        total_weight=f"{total_weight:.2f}",
        total_volume=f"{total_volume:.3f}",
        price=f"{price:.2f}",
        full_name=data.get("full_name"),
        phone=data.get("phone_number")
    )

    # Проверка бонусов
    bonus = safe_float(await get_bonus_kilograms(user_id))
    max_allowed = safe_float(await calculate_max_debit_limit(total_weight))
    usable = min(bonus, max_allowed)

    if usable > 0:
        await state.update_data(initial_price=price)
        await state.set_state(DeliveryOrder.check_bonus_debit)

        await event_message.answer( 
            summary + "\n\n" + translations["messages"][lang]["bonus_debit_prompt"].format(
                current_bonus=f"{bonus:.2f}",
                max_usable=f"{usable:.2f}"
            ),
            reply_markup=get_bonus_debit_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    # Если бонусов нет → сразу к подтверждению
    await state.set_state(DeliveryOrder.confirm_order)
    await event_message.answer(
        summary,
        # Используем новую клавиатуру
        reply_markup=get_confirm_order_keyboard_with_manager(lang), 
        parse_mode=ParseMode.MARKDOWN
    )
    
# --------------------------
# 6) Списание бонусов (ОБНОВЛЕНО: Использует новую клаву в конце)
# --------------------------
@order_router.callback_query(F.data == "debit_bonus", DeliveryOrder.check_bonus_debit)
async def bonus_yes(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    data = await state.get_data()

    total_weight = safe_float(data["total_weight"])
    price = safe_float(data["initial_price"])
    current_bonus = safe_float(await get_bonus_kilograms(user_id))
    max_allowed = safe_float(await calculate_max_debit_limit(total_weight))

    debit = min(current_bonus, max_allowed)

    # Расчёт скидки
    usd_per_kg = price / total_weight if total_weight > 0 else 0
    discount = debit * usd_per_kg
    new_price = max(0, price - discount)

    await state.update_data(
        calculated_price=new_price,
        bonus_debited_amount=debit
    )

    await callback.message.edit_text(
        f"✨ Скидка применена.\n\n"
        f"До скидки: {price:.2f} USD\n"
        f"Списано: {debit:.2f} кг (скидка {discount:.2f} USD)\n"
        f"Итог: {new_price:.2f} USD\n\n"
        f"Нажмите подтвердить.",
        # Используем новую клавиатуру
        reply_markup=get_confirm_order_keyboard_with_manager(lang), 
        parse_mode=ParseMode.MARKDOWN
    )

    await state.set_state(DeliveryOrder.confirm_order)


@order_router.callback_query(F.data == "skip_debit", DeliveryOrder.check_bonus_debit)
async def bonus_skip(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    user_id = callback.from_user.id
    lang = await get_user_language(user_id)
    data = await state.get_data()

    price = safe_float(data["initial_price"])
    await state.update_data(calculated_price=price, bonus_debited_amount=0)

    dims = data["dimensions"]
    route = data["route_name"]
    total_weight = safe_float(data["total_weight"])
    total_volume = safe_float(data["total_volume"])

    summary = translations["messages"][lang]["order_summary"].format(
        route=route,
        dimensions=dims,
        total_weight=f"{total_weight:.2f}",
        total_volume=f"{total_volume:.3f}",
        price=f"{price:.2f}",
        full_name=data["full_name"],
        phone=data["phone_number"]
    )

    await callback.message.edit_text(
        summary + "\n\n" + translations["messages"][lang]["skip_debit_message"],
        # Используем новую клавиатуру
        reply_markup=get_confirm_order_keyboard_with_manager(lang), 
        parse_mode=ParseMode.MARKDOWN
    )

    await state.set_state(DeliveryOrder.confirm_order)
    
# --------------------------
# 7) Финальное подтверждение (Добавление хендлера менеджера)
# --------------------------
@order_router.callback_query(F.data == "contact_manager", DeliveryOrder.confirm_order)
async def contact_manager_step(callback: CallbackQuery, state: FSMContext):
    # Хендлер уже настроен
        lang = await get_user_language(callback.from_user.id)
        await callback.answer(translations["messages"][lang]["manager_contact_answer"], show_alert=True)
    # ❗ Никакого изменения состояния, просто ответ
    
@order_router.callback_query(F.data.in_({"confirm_final_order", "cancel_order"}), DeliveryOrder.confirm_order)
async def final_step(callback: CallbackQuery, bot: Bot, state: FSMContext):
    
    await callback.answer()
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    data = await state.get_data()

    # CANCEL
    if callback.data == "cancel_order":
        await callback.message.edit_text(translations["messages"][lang]["order_cancelled"])
        await callback.message.answer(translations["start"][lang], reply_markup=get_main_menu_inline_keyboard(lang))
        await state.clear()
        return

    # CONFIRM
    bonus_debited = safe_float(data.get("bonus_debited_amount", 0))
    total_weight = safe_float(data["total_weight"])
    final_price = safe_float(data["calculated_price"])

    # Реальное списание бонусов
    if bonus_debited > 0:
        await debit_bonus_kilograms(user_id, bonus_debited, total_weight)

    # Запись заказа в SQL БД
    from services.orders import save_new_order_to_db
    inviter = await get_referrer_id(user_id)
    order_data = {
        "route": data.get('route_name', ''),
        "total_weight": total_weight,
        "total_volume": safe_float(data.get('total_volume', 0)),
        "price": final_price,
        "track_number": None,  # Трек-номер будет добавлен позже
    }
    await save_new_order_to_db(user_id, order_data, inviter)

    # Отправка менеджеру
    text = (
        f"🔔 *НОВЫЙ ЗАКАЗ*\n\n"
        f"*Клиент:* @{callback.from_user.username}\n"
        f"*ФИО:* {escape_md(data['full_name'])}\n"
        f"*Тел:* {escape_md(data['phone_number'])}\n"
        f"*Маршрут:* {escape_md(data['route_name'])}\n"
        f"*Габариты:* {escape_md(data['dimensions'])}\n"
        f"*Вес:* {total_weight:.2f} кг\n"
        f"*Объём:* {safe_float(data['total_volume']):.3f} м³\n"
        f"*Цена:* {final_price:.2f} USD\n"
        f"{'Списано бонусов: ' + str(bonus_debited) + ' кг' if bonus_debited else ''}"
    )

    try:
        await bot.send_message(MANAGER_CHAT_ID, text, parse_mode=ParseMode.MARKDOWN)
    except:
        pass

    # Локальная БД
    await save_new_order_data(user_id, data)

    await callback.message.edit_text(translations["messages"][lang]["order_final_success"])
    await callback.message.answer(translations["start"][lang], reply_markup=get_main_menu_inline_keyboard(lang))
    await state.clear()