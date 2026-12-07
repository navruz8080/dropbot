from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.enums.parse_mode import ParseMode # Добавлено для edit_text
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from sqlalchemy.ext.asyncio import AsyncSession
import asyncio

# Импорты сервисов
from services.users import get_user_profile
from services.packages_service import get_user_packages
from services.translations import translations
from services.address_formatter import format_address, get_user_address_info, WAREHOUSE_ONELINE 

# Импорты состояний (нужны только TrackStates для унификации!)
# PackageStates оставлено, если используется в других местах этого файла,
# но его FSM-логика для добавления трека удалена.
from states.user_packages import PackageStates 
from states.tracks import TrackStates # ❗ ИМПОРТИРОВАНО ДЛЯ УНИФИКАЦИИ

# Импорты клавиатур
from keyboards.inline import (
    get_os_selection_keyboard, 
    get_skip_description_keyboard,
    # ❗ ИМПОРТИРОВАНО: Нужна для унифицированного процесса
    get_menu_only_keyboard 
) 


packages_router = Router()

# Универсальные видео-инструкции (одни и те же для всех маркетплейсов).
# Подставьте реальные Telegram file_id.
ANDROID_ADDRESS_VIDEO_FILE_ID = "BAACAgIAAxkBAAI4nGmhPsGuKMVIXoctQoyOWK8-n7USAAJ7mAACcQABCEnAlDGznuYkBzoE"
IOS_ADDRESS_VIDEO_FILE_ID = "BAACAgIAAxkBAAI4oGmhPxXx_MB1Q05lIHOjIKkKJn9SAAJ-mAACcQABCEmahgLlJF9VSzoE"

GET_VIDEO_ID_FLAG = "get_video_id_mode"


# -----------------------------------------------------------
# 🛠️ ВСПОМОГАТЕЛЬНАЯ ФУНКЦИЯ: Безопасный ответ на callback query
# -----------------------------------------------------------
async def safe_answer_callback(call: CallbackQuery, text: str = "", show_alert: bool = False):
    """
    Безопасно отвечает на callback query, обрабатывая ошибки старых запросов.
    """
    try:
        await call.answer(text=text, show_alert=show_alert)
    except TelegramBadRequest:
        # Старый callback query или другая ошибка - игнорируем
        pass


@packages_router.message(F.text == "/get_video_id")
async def start_get_video_id(message: Message, state: FSMContext):
    await state.update_data(**{GET_VIDEO_ID_FLAG: True})
    await message.answer(
        "📥 Режим получения file_id включен.\n\n"
        "Отправьте видео (или документ с видео), и я пришлю его file_id.\n"
        "Для отмены отправьте /cancel_get_video_id"
    )


@packages_router.message(F.text == "/cancel_get_video_id")
async def cancel_get_video_id(message: Message, state: FSMContext):
    data = await state.get_data()
    if data.get(GET_VIDEO_ID_FLAG):
        await state.update_data(**{GET_VIDEO_ID_FLAG: False})
        await message.answer("❌ Режим получения file_id выключен.")
    else:
        await message.answer("ℹ️ Режим получения file_id не был включен.")


@packages_router.message(F.video | F.document)
async def return_video_file_id(message: Message, state: FSMContext):
    data = await state.get_data()
    if not data.get(GET_VIDEO_ID_FLAG):
        return

    file_id = None
    file_kind = "video"
    if message.video:
        file_id = message.video.file_id
    elif message.document:
        file_id = message.document.file_id
        file_kind = "document"

    if not file_id:
        await message.answer("❌ Не удалось получить file_id. Попробуйте еще раз.")
        return

    await message.answer(
        f"✅ file_id ({file_kind}):\n\n<code>{file_id}</code>",
        parse_mode=ParseMode.HTML
    )


# -----------------------------------------------------------
# 🛠️ КОЛЛБЭКИ ОС (упрощённый вариант, без маркетплейса)
# -----------------------------------------------------------
OS_CALLBACKS = [
    "addr_ios", "addr_android",
    # Оставляем старые для обратной совместимости
    "instr_pdd_ios", "instr_pdd_android",
    "instr_1688_ios", "instr_1688_android",
    "instr_taobao_ios", "instr_taobao_android",
    "instr_poizon_ios", "instr_poizon_android",
]


def _os_selection_keyboard(lang: str) -> InlineKeyboardMarkup:
    """Клавиатура выбора ОС — без маркетплейсов."""
    back_text = translations["buttons"][lang].get("menu", "🏠 Меню")
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🍎 Apple iOS",  callback_data="addr_ios")],
        [InlineKeyboardButton(text="🤖 Android",    callback_data="addr_android")],
        [InlineKeyboardButton(text=back_text,        callback_data="menu")],
    ])


@packages_router.callback_query(F.data == "parcel_create")
async def parcel_create_menu(call: CallbackQuery):
    profile = await get_user_profile(call.from_user.id)
    lang = profile["language"]

    text = {
        "ru": "📱 Выберите вашу операционную систему:",
        "tj": "📱 Системаи амалиётии худро интихоб кунед:",
        "uz": "📱 Operatsion tizimingizni tanlang:",
    }.get(lang, "📱 Выберите вашу операционную систему:")

    try:
        await call.message.edit_text(text, reply_markup=_os_selection_keyboard(lang))
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e).lower():
            await call.message.answer(text, reply_markup=_os_selection_keyboard(lang))

    await safe_answer_callback(call)


# -----------------------------------------------------------
# ✅ ХЕНДЛЕР: Показать адрес по выбранной ОС
# -----------------------------------------------------------
@packages_router.callback_query(F.data.in_(OS_CALLBACKS))
async def send_formatted_address(call: CallbackQuery, session: AsyncSession):
    await safe_answer_callback(call)
    user_id = call.from_user.id
    profile = await get_user_profile(user_id)
    lang = profile["language"]

    # Определяем ОС — поддерживаем и новый формат (addr_ios) и старый (instr_pdd_ios)
    parts = call.data.split('_')
    os_type = parts[-1]   # последний кусок всегда "ios" или "android"

    # Если у пользователя ещё нет кода — генерируем прямо сейчас
    from services.user_code import get_user_code, assign_user_code
    if not await get_user_code(user_id):
        await assign_user_code(user_id)

    address_data = await get_user_address_info(user_id)
    user_code   = address_data.get("user_code")
    user_data   = address_data.get("user_data", "")
    combined    = address_data.get("combined_data", "")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=translations["buttons"][lang].get("add_track", "➕ Добавить трек"),
            callback_data="small_add_track",
        )],
        [InlineKeyboardButton(
            text=translations["buttons"][lang].get("back_to_menu", "🏠 Меню"),
            callback_data="parcel_create",
        )],
    ])

    if os_type == "ios":
        # iOS — 3 сообщения:
        # 1. Адрес склада (копируется отдельно)
        # 2. Код получателя (копируется отдельно)
        # 3. Подсказка обычным текстом (не копируется вместе с кодом)

        label_warehouse = {
            "ru": "📦 *Адрес склада:*",
            "tj": "📦 *Суроғаи анбор:*",
            "uz": "📦 *Ombor manzili:*",
        }.get(lang, "📦 *Адрес склада:*")

        label_recipient = {
            "ru": "👤 *Данные получателя:*",
            "tj": "👤 *Маълумоти қабулкунанда:*",
            "uz": "👤 *Qabul qiluvchi ma'lumotlari:*",
        }.get(lang, "👤 *Данные получателя:*")

        await call.message.answer(
            f"{label_warehouse}\n```\n{WAREHOUSE_ONELINE}\n```",
            parse_mode=ParseMode.MARKDOWN,
        )

        if user_code:
            hint_text = {
                "ru": "💡 _Нажми на код выше — он скопируется. Вставь его в поле «Получатель» при оформлении заказа._",
                "tj": "💡 _Рамзро дар боло пахш кунед — нусхабардорӣ мешавад. Онро дар майдони «Қабулкунанда» гузоред._",
                "uz": "💡 _Yuqoridagi kodni bosing — u nusxalanadi. Buyurtma berishda «Qabul qiluvchi» maydoniga joylashtiring._",
            }.get(lang, "💡 _Нажми на код выше — он скопируется._")

            await call.message.answer(
                f"{label_recipient}\n```\n{user_data}\n```",
                parse_mode=ParseMode.MARKDOWN,
            )
            await call.message.answer(
                hint_text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=kb,
            )
        else:
            await call.message.answer(
                f"{label_recipient}\n```\n{user_data}\n```",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=kb,
            )
    else:
        # Android — один объединённый блок, без подсказок (они копируются вместе с текстом)
        await call.message.answer(
            f"```\n{combined}\n```",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=kb,
        )


# -----------------------------------------------------------
# ➕ ДОБАВИТЬ ТРЕК-НОМЕР (УНИФИЦИРОВАННАЯ ТОЧКА ВХОДА / ПЕРЕНАПРАВЛЕНИЕ)
# -----------------------------------------------------------
@packages_router.callback_query(F.data == "small_add_track")
async def small_add_track_redirect(call: CallbackQuery, state: FSMContext):
    """
    Унифицирует процесс добавления трека, перенаправляя пользователя 
    в FSM, управляемый handlers/tracks.py.
    """
    await safe_answer_callback(call)
    
    profile = await get_user_profile(call.from_user.id)
    lang = profile["language"]
    
    # 1. Устанавливаем унифицированное состояние FSM из tracks.py
    await state.set_state(TrackStates.waiting_track_number) 
    
    # 2. Редактируем сообщение, чтобы очистить старое меню и начать новый процесс
    await call.message.edit_text(
        {
            "ru": "🔢 Введите *трек-номер*: ",
            "tj": "🔢 *Трек-рақам* ворид кунед:",
            # Узбекская кириллица
            "uz": "🔢 *Трек-рақамни* киритинг:"
        }[lang],
        reply_markup=get_menu_only_keyboard(lang),
        parse_mode=ParseMode.MARKDOWN
    )


# ---------------------------------------------------------------------------------------------------
# ❌ НИЖЕ СТАРАЯ КОНФЛИКТНАЯ ЛОГИКА БЫЛА УДАЛЕНА И ПЕРЕНЕСЕНА В handlers/tracks.py
# ---------------------------------------------------------------------------------------------------
# ❌ package_desc_skipped (УДАЛЕН - теперь обрабатывается в tracks.py)
# ❌ package_desc_entered (УДАЛЕН - теперь обрабатывается в tracks.py)
# ---------------------------------------------------------------------------------------------------