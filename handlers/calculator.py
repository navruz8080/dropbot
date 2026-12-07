from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.enums.parse_mode import ParseMode

# ❗ INLINE-КЛАВИАТУРЫ (ОБНОВЛЕНО)
from keyboards.inline import (
    get_routes_inline_keyboard,
    get_main_menu_inline_keyboard,
    # ЗАМЕНА: get_back_to_menu_inline_keyboard
    get_menu_inline_keyboard,              # <-- Используется для "Меню" (на шагах маршрута)
    get_back_and_menu_inline_keyboard,     # <-- Используется для "Назад + Меню" (на шагах ввода чисел)
    get_confirm_dimensions_inline_keyboard
)

# IMPORTS
from services.users import user_lang, get_bonus_kilograms, get_user_language
from services.translations import translations
from services.prices import calculate_price_full
from states.delivery import DeliveryOrder # Импортируем для перехода в FSM

# ⚠️ КОНФИГУРАЦИЯ МЕНЕДЖЕРА
MANAGER_CHAT_ID = -1002974305373


class CalcStates(StatesGroup):
    """Состояния для пошагового сбора данных о грузе."""
    waiting_for_route_from = State()
    waiting_for_route_to = State()
    waiting_for_length = State()
    waiting_for_width = State()
    waiting_for_height = State()
    waiting_for_weight_per_item = State()
    waiting_for_quantity = State()


calculator_router = Router()


# -----------------------------------------------------------
# 0. МЕНЮ / НАЗАД
# -----------------------------------------------------------

@calculator_router.callback_query(F.data == "go_to_menu")
async def handle_menu_button_calc_inline(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    await state.clear()
    await callback.answer()

    await callback.message.edit_text(
        translations["start"][lang],
        reply_markup=get_main_menu_inline_keyboard(lang)
    )


@calculator_router.callback_query(F.data == "calc_back_step") # 🛠️ ИСПРАВЛЕНИЕ: Изменено с "calc_back" на "calc_back_step"
async def process_back_from_step(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    lang = await get_user_language(callback.from_user.id)
    current_state = await state.get_state()

    state_map = {
        CalcStates.waiting_for_width.state: (CalcStates.waiting_for_length, "prompt_length"),
        CalcStates.waiting_for_height.state: (CalcStates.waiting_for_width, "prompt_width"),
        CalcStates.waiting_for_weight_per_item.state: (CalcStates.waiting_for_height, "prompt_height"),
        CalcStates.waiting_for_quantity.state: (CalcStates.waiting_for_weight_per_item, "prompt_weight_item"),
        CalcStates.waiting_for_length.state: (CalcStates.waiting_for_route_to, "calc_intro_to"),
        CalcStates.waiting_for_route_to.state: (CalcStates.waiting_for_route_from, "calc_intro")
    }

    if current_state in state_map:
        prev_state, prompt_key = state_map[current_state]

        if prev_state in [
            CalcStates.waiting_for_route_from,
            CalcStates.waiting_for_route_to
        ]:
            is_from = prev_state == CalcStates.waiting_for_route_from
            await state.set_state(prev_state)

            return await callback.message.edit_text(
                translations["messages"][lang][prompt_key],
                reply_markup=get_routes_inline_keyboard(lang, is_from_step=is_from)
            )

        # Для шагов ввода чисел (L, W, H, W_item, Q) используем "Назад + Меню"
        await state.set_state(prev_state)
        return await callback.message.edit_text(
            translations["messages"][lang][prompt_key],
            # ЗАМЕНА: ИСПОЛЬЗУЕМ КЛАВИАТУРУ С КНОПКАМИ "НАЗАД + МЕНЮ"
            reply_markup=get_back_and_menu_inline_keyboard(lang) 
        )

    return await handle_menu_button_calc_inline(callback, state)


# -----------------------------------------------------------
# 1-2. ВЫБОР МАРШРУТА (INLINE)
# -----------------------------------------------------------

@calculator_router.callback_query(F.data.startswith("route_from_"))
async def process_route_from_inline(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    lang = await get_user_language(callback.from_user.id)

    route_index = int(callback.data.split("_")[-1])
    route_name = translations["routes_from"][lang][route_index]

    await state.update_data(route_from=route_name)

    await callback.message.edit_text(
        translations["messages"][lang]["calc_intro_to"],
        reply_markup=get_routes_inline_keyboard(lang, is_from_step=False)
    )
    await state.set_state(CalcStates.waiting_for_route_to)


@calculator_router.callback_query(F.data.startswith("route_to_"))
async def process_route_to_inline(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    lang = await get_user_language(callback.from_user.id)

    route_index = int(callback.data.split("_")[-1])
    route_name = translations["routes_to"][lang][route_index]

    await state.update_data(route_to=route_name)

    await callback.message.edit_text(
        translations["messages"][lang]["prompt_length"],
        # ЗАМЕНА: ИСПОЛЬЗУЕМ КЛАВИАТУРУ С КНОПКАМИ "НАЗАД + МЕНЮ"
        reply_markup=get_back_and_menu_inline_keyboard(lang) 
    )
    await state.set_state(CalcStates.waiting_for_length)


# -----------------------------------------------------------
# 3–7. ВВОД ЧИСЕЛ
# -----------------------------------------------------------

async def validate_and_process_number(message: Message, state: FSMContext, next_state: State, data_key: str, next_prompt_key: str):
    lang = await get_user_language(message.from_user.id)
    text = message.text

    try:
        value = float(text.replace(",", "."))
        if value <= 0:
            raise ValueError()

        if data_key == "quantity":
            value = int(value)

    except:
        return await message.answer(translations["messages"][lang]["error_invalid_number"])

    await state.update_data({data_key: value})
    await state.set_state(next_state)

    await message.answer(
        translations["messages"][lang][next_prompt_key],
        # ЗАМЕНА: ИСПОЛЬЗУЕМ КЛАВИАТУРУ С КНОПКАМИ "НАЗАД + МЕНЮ"
        reply_markup=get_back_and_menu_inline_keyboard(lang) 
    )


@calculator_router.message(CalcStates.waiting_for_length)
async def process_length(message: Message, state: FSMContext):
    await validate_and_process_number(message, state, CalcStates.waiting_for_width, "length", "prompt_width")


@calculator_router.message(CalcStates.waiting_for_width)
async def process_width(message: Message, state: FSMContext):
    await validate_and_process_number(message, state, CalcStates.waiting_for_height, "width", "prompt_height")


@calculator_router.message(CalcStates.waiting_for_height)
async def process_height(message: Message, state: FSMContext):
    await validate_and_process_number(message, state, CalcStates.waiting_for_weight_per_item, "height", "prompt_weight_item")


@calculator_router.message(CalcStates.waiting_for_weight_per_item)
async def process_weight_per_item(message: Message, state: FSMContext):
    await validate_and_process_number(message, state, CalcStates.waiting_for_quantity, "weight_per_item", "prompt_quantity")


# -----------------------------------------------------------
# 8. ВВОД КОЛИЧЕСТВА — ФИНАЛЬНЫЙ ШАГ РАСЧЁТА
# -----------------------------------------------------------

@calculator_router.message(CalcStates.waiting_for_quantity)
async def process_quantity(message: Message, state: FSMContext):
    lang = await get_user_language(message.from_user.id)

    try:
        quantity = int(message.text)
        if quantity <= 0:
            raise ValueError
    except:
        return await message.answer(translations["messages"][lang]["error_invalid_number"])

    await state.update_data(quantity=quantity)
    data = await state.get_data()

    total_volume = (data['length'] / 100) * (data['width'] / 100) * (data['height'] / 100) * data['quantity']
    total_weight = data['weight_per_item'] * data['quantity']

    route_label = f"{data['route_from']} → {data['route_to']}"
    dimensions_summary = f"{data['length']}x{data['width']}x{data['height']} см, {data['quantity']} шт."

    user_id = message.from_user.id
    # FIX: Используем правильный ключ price, чтобы не было конфликта в order_placement
    price = await calculate_price_full(user_id, data['route_from'], data['route_to'], data)

    if price is None:
        await message.answer(translations["messages"][lang]["error"], reply_markup=get_main_menu_inline_keyboard(lang))
        await state.clear()
        return

    await state.update_data(
        total_volume=round(total_volume, 3),
        total_weight=round(total_weight, 2),
        route_name=route_label,
        # Сохраняем цену в ключе 'calculated_price', как ожидает order_placement
        calculated_price=round(price, 2),
        initial_price=round(price, 2),
        dimensions=dimensions_summary
    )

    data = await state.get_data()

    result_message = translations["messages"][lang]["calc_result_full"].format(
        route=route_label,
        price=f"{data['calculated_price']:.2f} USD"
    )

    current_bonus_balance = await get_bonus_kilograms(user_id)
    if current_bonus_balance > 0:
        result_message += "\n\n" + translations["messages"][lang]["bonus_available_calc"].format(
            current_bonus=f"{current_bonus_balance:.2f}"
        )

    # ❗ ИСПОЛЬЗУЕМ get_menu_inline_keyboard ДЛЯ ОСНОВНОЙ КЛАВИАТУРЫ
    order_keyboard = get_menu_inline_keyboard(lang).inline_keyboard 

    order_button = InlineKeyboardButton(
        text=translations["buttons"][lang]["start_order"],
        callback_data="start_delivery_order"
    )

    order_keyboard.insert(0, [order_button])

    # 🚨 НОВОЕ: Удаляем клавиатуру из сообщения, куда пользователь ввел количество
    try:
        await message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
        
    # 🚨 НОВОЕ: Отправляем новое сообщение, чтобы избежать конфликтов со старыми колбэками
    await message.answer(
        result_message,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=order_keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


# -----------------------------------------------------------
# 9. КНОПКА "ОФОРМИТЬ" (ВОЗВРАЩАЕМ ФИЛЬТР СОСТОЯНИЯ)
# -----------------------------------------------------------

@calculator_router.callback_query(
    F.data == "start_delivery_order",
    CalcStates.waiting_for_quantity, 
)
async def process_start_delivery_order(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    data = await state.get_data()
    dimensions_text = data.get("dimensions", "Не указано")

    await state.set_data(data)
    
    # Переход в состояние из другого FSM-класса
    await state.set_state(DeliveryOrder.confirm_dimensions)

    await callback.answer()

    # Убираем старую клавиатуру
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        # Может возникнуть ошибка, если сообщение старое и его нельзя отредактировать
        pass

    await callback.message.answer(
        translations["messages"][lang]["confirm_dimensions"].format(dimensions=dimensions_text),
        reply_markup=get_confirm_dimensions_inline_keyboard(lang),
        parse_mode=ParseMode.MARKDOWN
    )
    
    
# -----------------------------------------------------------
# 10. ОБРАБОТЧИКИ НАВИГАЦИИ С ЭКРАНА ПОДТВЕРЖДЕНИЯ ГАБАРИТОВ
# -----------------------------------------------------------

# 10.1. Кнопка "Назад" (возврат к вводу количества)
@calculator_router.callback_query(
    F.data == "calc_back_to_quantity",
    DeliveryOrder.confirm_dimensions
)
async def handle_back_to_quantity_from_confirm(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)
    
    await callback.answer()
    
    # 1. Возвращаемся в состояние ожидания количества (CalcStates)
    await state.set_state(CalcStates.waiting_for_quantity)
    
    # 2. Редактируем сообщение, чтобы запросить количество
    try:
        await callback.message.edit_text(
            translations["messages"][lang]["prompt_quantity"],
            reply_markup=get_back_and_menu_inline_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
    except Exception:
        await callback.message.answer(
            translations["messages"][lang]["prompt_quantity"],
            reply_markup=get_back_and_menu_inline_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )

# 10.2. Кнопка "Изменить размеры" (возврат к вводу длины)
@calculator_router.callback_query(
    F.data == "edit_dims",
    DeliveryOrder.confirm_dimensions 
)
async def handle_edit_dimensions(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)
    
    await callback.answer()
    
    # 1. Возвращаемся в состояние ожидания длины (CalcStates)
    await state.set_state(CalcStates.waiting_for_length)
    
    # 2. Редактируем сообщение, чтобы запросить длину
    try:
        await callback.message.edit_text(
            translations["messages"][lang]["prompt_length"],
            reply_markup=get_back_and_menu_inline_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
    except Exception:
        await callback.message.answer(
            translations["messages"][lang]["prompt_length"],
            reply_markup=get_back_and_menu_inline_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )