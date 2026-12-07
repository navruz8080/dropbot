from aiogram import Router, F
from aiogram.types import Message, ReplyKeyboardRemove, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.enums.parse_mode import ParseMode

from states.registration import Registration as RegistrationSteps # Ваш оригинальный импорт
from services.users import create_user_profile, user_lang, get_user_language
from services.translations import translations
from services.pvz import get_pvz_id_by_name
from services.user_code import assign_user_code, ensure_user_code_matches_pvz

from database.db import async_session 

# Клавиатуры
from keyboards.keyboards import get_contact_keyboard
from keyboards.inline import (
    get_confirm_registration_inline_keyboard,
    get_pvz_choose_keyboard,
    get_parcel_menu_keyboard,
)

registration_router = Router()


# -------------------------------------------------------------------
# 🟢 ИСПРАВЛЕННАЯ ФУНКЦИЯ: Безопасный перезапуск FSM
# -------------------------------------------------------------------
async def _safe_restart_registration(callback_or_message, state: FSMContext, lang: str):
    """
    Очищает FSM и начинает регистрацию заново при потере данных.
    
    Исправлено: Используется edit_text (None) для Inline-клавиатур 
    и answer (ReplyKeyboardRemove) для Reply-клавиатур, чтобы избежать ValidationError.
    """
    await state.clear()
    
    prompt_text = translations["messages"][lang]["prompt_full_name"]
    privacy_note = translations["messages"][lang].get("privacy_reg_note")
    if privacy_note:
        prompt_text = f"{prompt_text}\n\n{privacy_note}"

    if isinstance(callback_or_message, CallbackQuery):
        # 1. Редактируем сообщение, чтобы убрать Inline-клавиатуру (reply_markup=None)
        await callback_or_message.message.edit_text(
            prompt_text,
            reply_markup=None
        )
        # 2. Отправляем новое сообщение, чтобы убрать Reply-клавиатуру (ReplyKeyboardRemove)
        #    Если Reply-клавиатуры нет, это сообщение просто добавит текст.
        await callback_or_message.message.answer(
             prompt_text,
             reply_markup=ReplyKeyboardRemove()
        )
    
    elif isinstance(callback_or_message, Message):
        # 3. Если это Message, просто отправляем ответ с удалением Reply-клавиатуры.
        await callback_or_message.answer(
            prompt_text,
            reply_markup=ReplyKeyboardRemove()
        )
    
    await state.set_state(RegistrationSteps.get_full_name)


# -------------------------------------------------------------------
# 1. Запуск регистрации
# -------------------------------------------------------------------
async def start_registration(message: Message, state: FSMContext, lang: str):
    from services.banned_users import BAN_MESSAGE, is_user_banned
    user_id = message.from_user.id if message.from_user else None
    if user_id and await is_user_banned(user_id):
        await message.answer(BAN_MESSAGE)
        await state.clear()
        return
    await state.set_state(RegistrationSteps.get_full_name)

    prompt_text = translations["messages"][lang]["prompt_full_name"]
    privacy_note = translations["messages"][lang].get("privacy_reg_note")
    if privacy_note:
        prompt_text = f"{prompt_text}\n\n{privacy_note}"

    await message.answer(
        prompt_text,
        reply_markup=ReplyKeyboardRemove()
    )


# -------------------------------------------------------------------
# 2. ФИО
# -------------------------------------------------------------------
@registration_router.message(RegistrationSteps.get_full_name)
async def process_full_name(message: Message, state: FSMContext):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)

    if not message.text or len(message.text.strip()) < 3:
        await message.answer(translations["messages"][lang]["error_invalid_name"])
        return

    await state.update_data(full_name=message.text.strip())
    await state.set_state(RegistrationSteps.get_phone_number)

    await message.answer(
        translations["messages"][lang]["prompt_phone"],
        reply_markup=get_contact_keyboard(lang)
    )


# -------------------------------------------------------------------
# 3. Телефон
# -------------------------------------------------------------------

@registration_router.message(RegistrationSteps.get_phone_number, F.contact)
async def process_phone_number_via_contact(message: Message, state: FSMContext):
    await _save_and_go_next(message, state, message.contact.phone_number)


@registration_router.message(RegistrationSteps.get_phone_number)
async def process_phone_number_via_text(message: Message, state: FSMContext):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)

    phone = message.text.strip()

    if not phone or not phone.replace("+", "").replace(" ", "").isdigit():
        await message.answer(translations["messages"][lang]["error_invalid_phone"])
        return

    await _save_and_go_next(message, state, phone)


async def _save_and_go_next(message: Message, state: FSMContext, phone_number: str):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)

    await state.update_data(phone_number=phone_number)

    # скрываем клавиатуру корректно
    invisible_char = "\u2063"
    temp_msg = await message.answer(invisible_char, reply_markup=ReplyKeyboardRemove())
    try:
        await temp_msg.delete()
    except:
        pass

    # Переход сразу к выбору ПВЗ (категория всегда cargo_less)
    await state.update_data(cargo_category="cargo_less")
    await state.set_state(RegistrationSteps.choose_pvz)

    await message.answer(
        translations["messages"][lang].get("prompt_choose_pvz", "📍 Выберите ближайший пункт выдачи:"),
        reply_markup=get_pvz_choose_keyboard(lang)
    )


# -------------------------------------------------------------------
# 4. Выбор ПВЗ
# -------------------------------------------------------------------
@registration_router.callback_query(RegistrationSteps.choose_pvz)
async def choose_pvz_handler(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    # карта выбора (лучше импортировать из keyboards/inline.py, но оставляем здесь для совместимости)
    pvz_map = {
        "pvz_19": "19-й микрорайон Худжанд",
        "pvz_spitamen": "Спитаменский район",
    }

    pvz_key = callback.data
    
    # 💥 ИСПРАВЛЕНИЕ 5.1: Проверка на наличие ключа (защита от нажатия кнопок меню)
    if pvz_key not in pvz_map:
        await callback.answer(translations["error_choose_pvz"][lang], show_alert=True)
        return

    pvz_name = pvz_map[pvz_key]

    data = await state.get_data()
    
    # 💥 ИСПРАВЛЕНИЕ 5.2: Проверка на потерю данных FSM (защита от KeyError: 'full_name')
    full_name = data.get("full_name")
    phone_number = data.get("phone_number")
    
    if not full_name or not phone_number:
        await callback.answer(translations["error_registration_lost"][lang], show_alert=True)
        await _safe_restart_registration(callback, state, lang)
        return
    
    await state.update_data(pvz=pvz_name)
    summary_template = translations["messages"][lang]["registration_summary"]

    summary_text = summary_template.format(
        full_name=full_name, # Используем проверенную переменную
        phone=phone_number    # Используем проверенную переменную
    ) + f"\n{translations['category_cargo_less'][lang]}\n📍 ПВЗ: **{pvz_name}**"

    await state.set_state(RegistrationSteps.confirm_data)

    msg = await callback.message.edit_text(
        summary_text,
        reply_markup=get_confirm_registration_inline_keyboard(lang),
        parse_mode=ParseMode.MARKDOWN
    )

    await state.update_data(confirmation_message_id=msg.message_id)


# -------------------------------------------------------------------
# 6. Подтверждение регистрации
# -------------------------------------------------------------------
@registration_router.callback_query(F.data == "confirm_reg", RegistrationSteps.confirm_data)
async def save_profile(callback: CallbackQuery, state: FSMContext):

    await callback.answer()
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    data = await state.get_data()
    
    # 💥 ИСПРАВЛЕНИЕ 6.1: Безопасное получение данных перед сохранением
    full_name = data.get("full_name")
    phone_number = data.get("phone_number")
    
    if not full_name or not phone_number:
        await callback.answer(translations["error_save_profile"][lang], show_alert=True)
        await _safe_restart_registration(callback, state, lang)
        return
    
    pvz_name = data.get("pvz")
    pvz_id_int = None

    if pvz_name:
        async with async_session() as session:
            pvz_id_int = await get_pvz_id_by_name(session, pvz_name)

        if pvz_id_int is None:
            await callback.message.answer(translations["messages"][lang]["error_pvz_not_found"])
            return

    success = await create_user_profile(
        user_id=user_id,
        full_name=full_name,
        phone_number=phone_number,
        lang=lang,
        pvz=pvz_id_int,
        cargo_category="cargo_less",
    )

    if success:
        # Генерируем уникальный код для нового пользователя
        user_code = await assign_user_code(user_id)
        # На всякий случай: если ранее код был выдан как NP0, а теперь выбран ПВЗ — чиним префикс
        try:
            user_code = await ensure_user_code_matches_pvz(user_id) or user_code
        except Exception:
            pass

        success_text = translations["messages"][lang]["registration_final_success"]
        code_notice = (
            f"\n\n🏷 *Ваш уникальный код:* `{user_code}`\n"
            "_Используйте его при заказе вместо ФИО и телефона — вставляйте в поле получателя._"
        )
        await callback.message.answer(
            success_text + code_notice,
            parse_mode=ParseMode.MARKDOWN,
        )
        await callback.message.answer(
            translations["parcel_menu_title"][lang],
            reply_markup=get_parcel_menu_keyboard(lang),
        )
    else:
        await callback.message.answer(translations["messages"][lang]["error"])

    await state.clear()


# -------------------------------------------------------------------
# 7. Перезапуск регистрации
# -------------------------------------------------------------------
@registration_router.callback_query(F.data == "restart_reg", RegistrationSteps.confirm_data)
async def restart_registration(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    lang = await get_user_language(user_id)

    # Использование _safe_restart_registration
    await _safe_restart_registration(callback, state, lang)


# -------------------------------------------------------------------
# 🟢 АЛИАС: Для импорта в handlers/menu.py
# -------------------------------------------------------------------
RegStates = RegistrationSteps