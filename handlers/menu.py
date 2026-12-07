from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.enums.parse_mode import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
import asyncio
from aiogram.fsm.state import State, StatesGroup
from html import escape
from sqlalchemy import text as sql_text
from database.db import async_session


# =================================================================
# 🟢 1. НОВЫЕ FSM СОСТОЯНИЯ ДЛЯ НАСТРОЕК
# =================================================================
class UpdateStates(StatesGroup):
    waiting_for_new_fio = State()
    waiting_for_new_phone = State()
    # PVZ использует RegStates.choose_pvz


class ServiceRequestStates(StatesGroup):
    waiting_track_number = State()
    waiting_declared_value = State()
    waiting_comment = State()

# 💥 ИМПОРТЫ ДЛЯ РАБОТЫ С ДАННЫМИ
from services.users import (
    user_lang,
    is_user_registered,
    get_user_profile,
    get_bonus_kilograms,
    update_user_full_name,
    update_user_phone,
    get_user_language,
    set_user_language,
    get_user_referrals,
    get_bonus_history,
    get_user_pvz,
)

# ❗ ИМПОРТЫ КЛАВИАТУР
from keyboards.inline import (
    get_language_inline_keyboard,
    get_routes_inline_keyboard,
    get_profile_inline_keyboard,
    get_menu_only_keyboard,
    get_referral_keyboard,
    get_support_keyboard,
    get_services_menu_keyboard,
    get_services_cancel_keyboard,
    get_services_rates_keyboard,
    get_parcel_menu_keyboard,
    get_pvz_choose_keyboard,
    get_onboarding_quick_keyboard,
    get_parcel_settings_keyboard,
    PRIVACY_URL,
)

from services.translations import translations
from services.orders import get_user_orders
from handlers.calculator import CalcStates 
from handlers.registration import start_registration, RegStates 
from services.user_flags import get_user_flag, set_user_flag
from services.additional_services import (
    get_service_catalog,
    get_service_item,
    get_user_loyalty_level,
    loyalty_level_label,
    get_user_loyalty_card,
    calculate_service_price,
    create_service_request,
)
from services.telegram_safe import safe_send_message
from services.giveaway import build_giveaway_block
from services.admin_access import is_bot_admin, bot_admin_ids
from keyboards.admin_keyboard import admin_main_kb

menu_router = Router()


def _inject_giveaway_into_menu(
    keyboard: InlineKeyboardMarkup,
    header: str,
    button_row: list,
) -> tuple[str, InlineKeyboardMarkup]:
    """Заменяет заголовок меню промо и добавляет кнопки первой строкой."""
    new_kb = InlineKeyboardMarkup(
        inline_keyboard=[button_row] + list(keyboard.inline_keyboard)
    )
    return header, new_kb


def _get_prohibited_goods_unified(lang: str) -> str:
    """
    Единый стиль раздела "Запрещённые товары" для всех языков.
    """
    texts = {
        "ru": (
            "<b>🚫 Запрещённые товары (Китай → Таджикистан)</b>\n\n"
            "<b>Нельзя отправлять:</b>\n"
            "• <b>Оружие и самооборона:</b> огнестрельное, пневматика, шокеры, перцовый газ, патроны — ввоз в РТ только с разрешения МВД.\n"
            "• <b>Наркотики и прекурсоры:</b> психотропные вещества; без лицензии государства — контрабанда.\n"
            "• <b>Взрывчатка и пиротехника:</b> порох, фейерверки, петарды.\n"
            "• <b>Легковоспламеняющееся:</b> бензин, растворители, лакокраска, газовые баллоны.\n"
            "• <b>Яды, химикаты, радиация.</b>\n"
            "• <b>Табак, снюс и вейпы:</b> одноразовые электронные сигареты в РТ запрещены к ввозу законом о табаке.\n"
            "• <b>Алкоголь:</b> коммерческий ввоз ограничен лицензией, карго не принимает.\n"
            "• <b>Деньги и ценности:</b> наличные, слитки, ценные бумаги, дорогие украшения.\n"
            "• <b>Контрафакт</b> и <b>лекарства без документов</b> (в т.ч. поддельные).\n"
            "• <b>Животные, растения, семена, почва.</b>\n"
            "• <b>Экстремистские материалы.</b>\n"
            "• <b>Товары 18+:</b> интим-товары, откровенное эротическое бельё, порнография (УК РТ, ст. 241).\n"
            "• <b>Шпионские устройства</b> и <b>дроны</b> без разрешений.\n\n"
            "<b>⚠️ Только после согласования:</b>\n"
            "• отдельные батареи и большие power bank;\n"
            "• жидкости и косметика большим объёмом;\n"
            "• продукты питания.\n\n"
            "<i>Если сомневаетесь — сначала напишите в поддержку: @droptj_support</i>"
        ),
        "tj": (
            "<b>🚫 Молҳои манъшуда (Чин → Тоҷикистон)</b>\n\n"
            "<b>Фиристодан манъ аст:</b>\n"
            "• <b>Яроқ ва муҳофизат:</b> оташфишон, пневматика, шокер, гази қаламфур, патрон — воридот ба ҶТ танҳо бо иҷозати ВКД.\n"
            "• <b>Нашъа ва прекурсорҳо:</b> моддаҳои психотропӣ; бе иҷозати давлат — қочоқ.\n"
            "• <b>Маводи тарканда ва пиротехника:</b> порох, фейерверк, петарда.\n"
            "• <b>Зуддаргиранда:</b> бензин, ҳалкунанда, рангу лак, баллони газ.\n"
            "• <b>Заҳр, химикат, радиатсия.</b>\n"
            "• <b>Тамоку, снюс ва вейп:</b> сигорҳои электронии якмаротиба дар ҶТ манъи воридот доранд.\n"
            "• <b>Машруботи спиртӣ:</b> воридоти тиҷоратӣ бо иҷозатнома, карго қабул намекунад.\n"
            "• <b>Пул ва арзишҳо:</b> нақд, слитка, коғазҳои қиматнок, ҷавоҳироти гарон.\n"
            "• <b>Қалбакӣ</b> ва <b>дору бе ҳуҷҷат</b> (аз ҷумла қалбакӣ).\n"
            "• <b>Ҳайвонот, растанӣ, тухмӣ, хок.</b>\n"
            "• <b>Маводи экстремистӣ.</b>\n"
            "• <b>Молҳои 18+:</b> молҳои интимӣ, либоси эротикӣ, порнография (КҶ ҶТ, м. 241).\n"
            "• <b>Дастгоҳҳои ҷосусӣ</b> ва <b>дронҳо</b> бе иҷозат.\n\n"
            "<b>⚠️ Танҳо пас аз мувофиқа:</b>\n"
            "• батареяи ҷудогона ва пауэрбанки калон;\n"
            "• моеъ ва косметикаи ҳаҷман калон;\n"
            "• маҳсулоти ғизоӣ.\n\n"
            "<i>Агар шубҳа дошта бошед — аввал ба дастгирӣ нависед: @droptj_support</i>"
        ),
        "uz": (
            "<b>🚫 Тақиқланган товарлар (Хитой → Тожикистон)</b>\n\n"
            "<b>Юбориш мумкин эмас:</b>\n"
            "• <b>Қурол ва ҳимоя:</b> ўқотар, пневматика, шокер, қалампир газ, патрон — киритиш фақат ИИВ рухсати билан.\n"
            "• <b>Гиёҳванд модда ва прекурсорлар:</b> психотроп моддалар; давлат лицензиясисиз — контрабанда.\n"
            "• <b>Портловчи ва пиротехника:</b> порох, фейерверк, петарда.\n"
            "• <b>Тез ёнувчи:</b> бензин, эритувчи, лак-бўёқ, газ баллони.\n"
            "• <b>Заҳар, кимё, радиация.</b>\n"
            "• <b>Тамаки, снюс ва вейп:</b> бир марталик электрон сигареталарни киритиш тамаки қонуни билан ман этилган.\n"
            "• <b>Спиртли ичимликлар:</b> тижорий киритиш лицензияли, карго қабул қилмайди.\n"
            "• <b>Пул ва қимматликлар:</b> нақд, қуйма, қимматли қоғоз, қиммат тақинчоқ.\n"
            "• <b>Қалбаки товар</b> ва <b>ҳужжатсиз дори</b> (шу жумладан қалбаки).\n"
            "• <b>Ҳайвон, ўсимлик, уруғ, тупроқ.</b>\n"
            "• <b>Экстремист материаллар.</b>\n"
            "• <b>18+ товарлар:</b> интим товарлар, очиқ эротик кийим, порнография (ЖК, 241-модда).\n"
            "• <b>Жосуслик қурилмалари</b> ва <b>дронлар</b> рухсатсиз.\n\n"
            "<b>⚠️ Фақат келишувдан сўнг:</b>\n"
            "• алоҳида батарея ва катта пауэрбанк;\n"
            "• катта ҳажмли суюқлик/косметика;\n"
            "• озиқ-овқат.\n\n"
            "<i>Иккилансангиз — аввал ёрдамга ёзинг: @droptj_support</i>"
        ),
    }
    return texts.get(lang, texts["ru"])


def _get_about_us_unified(lang: str) -> str:
    """
    Единый стиль раздела "О нас" с пометкой про оптовые склады.
    """
    texts = {
        "ru": (
            "<b>ℹ️ О нас — Drop Logistics</b>\n\n"
            "Мы более <b>15 лет</b> работаем в международной логистике и доставляем товары из стран СНГ, Европы и Азии.\n\n"
            "<b>Что вы получаете:</b>\n"
            "• быструю и безопасную доставку;\n"
            "• прозрачные условия;\n"
            "• поддержку на каждом этапе.\n\n"
            "<b>📦 Адреса складов</b>\n"
            "<i>Важно: ниже указаны адреса наших <b>оптовых складов</b> (не пункты выдачи).</i>\n\n"
            "<b>🇨🇳 Китай — Урумчи</b>\n"
            "📍 <code>新疆乌鲁木齐市红雁路257号131库房C-87号</code>\n"
            "📞 <code>13565880006</code>\n\n"
            "<b>🇨🇳 Китай — Иу</b>\n"
            "📍 <code>浙江省义乌市廿三里街道惠民路708号 988库</code>\n"
            "📞 <code>18066232225</code>\n\n"
            "<b>🇰🇿🇺🇿 Шымкент и Ташкент</b>\n"
            "📍 Адрес уточняйте у менеджера."
        ),
        "tj": (
            "<b>ℹ️ Дар бораи мо — Drop Logistics</b>\n\n"
            "Мо зиёда аз <b>15 сол</b> дар логистикаи байналмилалӣ фаъолият мекунем ва молҳоро аз кишварҳои ИДМ, Аврупо ва Осиё мерасонем.\n\n"
            "<b>Шумо чӣ мегиред:</b>\n"
            "• интиқоли зуд ва бехатар;\n"
            "• шартҳои шаффоф;\n"
            "• дастгирӣ дар ҳар марҳила.\n\n"
            "<b>📦 Нишони анборҳо</b>\n"
            "<i>Муҳим: дар поён нишонии <b>анборҳои оптовии</b> мо оварда шудааст (инҳо ПВЗ нестанд).</i>\n\n"
            "<b>🇨🇳 Хитой — Ӯрумчӣ</b>\n"
            "📍 <code>新疆乌鲁木齐市红雁路257号131库房C-87号</code>\n"
            "📞 <code>13565880006</code>\n\n"
            "<b>🇨🇳 Хитой — Иу</b>\n"
            "📍 <code>浙江省义乌市廿三里街道惠民路708号 988库</code>\n"
            "📞 <code>18066232225</code>\n\n"
            "<b>🇰🇿🇺🇿 Шымкент ва Тошканд</b>\n"
            "📍 Нишони дақиқро аз менеҷер пурсед."
        ),
        "uz": (
            "<b>ℹ️ Биз ҳақимизда — Drop Logistics</b>\n\n"
            "Биз <b>15 йилдан ортиқ</b> халқаро логистикада ишлаймиз ва МДҲ, Европа ҳамда Осиёдан товар етказиб берамиз.\n\n"
            "<b>Сиз оласиз:</b>\n"
            "• тез ва хавфсиз етказиб бериш;\n"
            "• шаффоф шартлар;\n"
            "• ҳар бир босқичда ёрдам.\n\n"
            "<b>📦 Омбор манзиллари</b>\n"
            "<i>Муҳим: қуйидаги манзиллар бизнинг <b>улгуржи омборлар</b> манзили (ПВЗ эмас).</i>\n\n"
            "<b>🇨🇳 Хитой — Урумчи</b>\n"
            "📍 <code>新疆乌鲁木齐市红雁路257号131库房C-87号</code>\n"
            "📞 <code>13565880006</code>\n\n"
            "<b>🇨🇳 Хитой — Иу</b>\n"
            "📍 <code>浙江省义乌市廿三里街道惠民路708号 988库</code>\n"
            "📞 <code>18066232225</code>\n\n"
            "<b>🇰🇿🇺🇿 Чимкент ва Тошкент</b>\n"
            "📍 Манзилни менежердан аниқлаштиринг."
        ),
    }
    return texts.get(lang, texts["ru"])


def _service_title(lang: str, service_key: str) -> str:
    item = get_service_item(service_key)
    if not item:
        return service_key
    return item.title.get(lang, item.title["ru"])


def _service_desc(lang: str, service_key: str) -> str:
    item = get_service_item(service_key)
    if not item:
        return ""
    return item.description.get(lang, item.description["ru"])


def _service_pricing(lang: str, service_key: str) -> str:
    item = get_service_item(service_key)
    if not item:
        return ""
    return item.pricing_note.get(lang, item.pricing_note["ru"])

# -----------------------------------------------------------------
# --- ГЛАВНЫЙ ХЕНДЛЕР МЕНЮ (ИСПРАВЛЕНИЕ №2) ---
# -----------------------------------------------------------------

@menu_router.message(F.text == "/menu")
@menu_router.callback_query(F.data == "menu")
async def cmd_menu(query: Message | CallbackQuery, state: FSMContext, bot: Bot):

    if isinstance(query, CallbackQuery):
        await query.answer()
        message = query.message
        user_id = query.from_user.id
    else:
        message = query
        user_id = query.from_user.id

    from_user = query.from_user if isinstance(query, CallbackQuery) else message.from_user

    lang = await get_user_language(user_id)

    await state.clear()

    profile = await get_user_profile(user_id)

    if (
        profile
        and profile.get("full_name")
        and profile.get("phone_number")
        and profile.get("pvz_id")
    ):

        menu_keyboard = get_parcel_menu_keyboard(lang)
        start_text = translations["parcel_menu_title"][lang]

        parse_mode_menu = ParseMode.MARKDOWN
        try:
            gw_header, gw_row = await build_giveaway_block(user_id, bot)
            if gw_header and gw_row:
                start_text, menu_keyboard = _inject_giveaway_into_menu(
                    menu_keyboard, gw_header, gw_row
                )
                parse_mode_menu = ParseMode.HTML
        except Exception:
            pass

        shown = await get_user_flag(user_id, "onboarding_seen")
        if not shown:
            onboarding_text = translations["messages"][lang].get(
                "onboarding_intro",
                (
                    "👋 Добро пожаловать в Drop!\n\n"
                    "Здесь вы можете:\n"
                    "📦 Рассчитать стоимость доставки\n"
                    "📄 Следить за посылками по трек-номеру\n"
                    "💬 Написать в поддержку в любое время\n\n"
                    "С чего начнём?"
                ),
            )
            if isinstance(query, CallbackQuery):
                try:
                    await message.edit_text(
                        onboarding_text,
                        reply_markup=get_onboarding_quick_keyboard(lang),
                    )
                except TelegramBadRequest:
                    await message.answer(
                        onboarding_text,
                        reply_markup=get_onboarding_quick_keyboard(lang),
                    )
            else:
                await message.answer(
                    onboarding_text,
                    reply_markup=get_onboarding_quick_keyboard(lang),
                )
            return

        if isinstance(query, CallbackQuery):
            try:
                await message.edit_text(
                    start_text,
                    reply_markup=menu_keyboard,
                    parse_mode=parse_mode_menu,
                )
            except TelegramBadRequest as e:
                if "message is not modified" in str(e).lower():
                    pass
                else:
                    try:
                        await message.answer(
                            start_text,
                            reply_markup=menu_keyboard,
                            parse_mode=parse_mode_menu,
                        )
                    except TelegramRetryAfter as retry_e:
                        await asyncio.sleep(retry_e.retry_after)
                        await message.answer(
                            start_text,
                            reply_markup=menu_keyboard,
                            parse_mode=parse_mode_menu,
                        )
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
                await message.answer(
                    start_text,
                    reply_markup=menu_keyboard,
                    parse_mode=parse_mode_menu,
                )
        else:
            try:
                await message.answer(
                    start_text,
                    reply_markup=menu_keyboard,
                    parse_mode=parse_mode_menu,
                )
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
                await message.answer(
                    start_text,
                    reply_markup=menu_keyboard,
                    parse_mode=parse_mode_menu,
                )

        if is_bot_admin(from_user):
            try:
                await message.answer("📋 Меню админки:", reply_markup=admin_main_kb())
            except Exception:
                pass

    else:
        await message.answer(
            translations["choose_lang"][lang],
            reply_markup=get_language_inline_keyboard(lang),
        )


@menu_router.message(Command("privacy"))
async def privacy_command(message: Message):
    lang = await get_user_language(message.from_user.id)
    text = translations["messages"][lang].get(
        "privacy_cmd_text",
        "Политика конфиденциальности Drop: какие данные собираем и зачем.",
    )
    btn = translations["messages"][lang].get("privacy_btn", "Политика конфиденциальности")
    await message.answer(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=btn, url=PRIVACY_URL),
        ]]),
    )


# -----------------------------------------------------------------
# --- ВЫБОР ЯЗЫКА (ПЕРЕСМОТРЕН) ---
# -----------------------------------------------------------------

@menu_router.callback_query(F.data.in_(["lang_ru", "lang_tj", "lang_uz"]))
async def set_lang(callback_query: CallbackQuery, state: FSMContext):

    await callback_query.answer()
    await state.clear() 
    
    user_id = callback_query.from_user.id
    lang = callback_query.data.split("_")[1] 
    # Сохраняем язык в БД
    await set_user_language(user_id, lang) 

    try:
        await callback_query.message.edit_text(
            translations["choose_lang"][lang]
            + "\n\n"
            + translations["messages"][lang].get("lang_selected", "Язык выбран."),
            reply_markup=None
        )
    except TelegramBadRequest:
        pass

    from services.banned_users import BAN_MESSAGE, is_user_banned
    if await is_user_banned(user_id):
        await callback_query.message.answer(BAN_MESSAGE)
        return

    if await is_user_registered(user_id):
        await cmd_menu(callback_query, state, callback_query.bot)
    else:
        await start_registration(callback_query.message, state, lang)


# -----------------------------------------------------------------
# --- КАЛЬКУЛЯТОР (отключён до полноценного запуска) ---
# -----------------------------------------------------------------
# @menu_router.callback_query(F.data == "menu_calc")
# @menu_router.callback_query(F.data == "onboarding_menu_calc")
# async def start_calc_handler(callback_query: CallbackQuery, state: FSMContext):
#     ...  # код сохранён в handlers/calculator.py


# -----------------------------------------------------------------
# --- МОИ ЗАКАЗЫ ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "menu_orders")
async def my_orders_handler(callback_query: CallbackQuery):

    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()
    await callback_query.message.bot.send_chat_action(callback_query.message.chat.id, "typing")

    orders = await get_user_orders(user_id)
    response_text = ""

    if not orders:
        response_text = translations["orders_no_orders"][lang]
    else:
        header = translations["orders_list_header"][lang]
        order_details = []
        
        for i, order in enumerate(orders[::-1][:10]): 
            order_info = translations["order_detail_template"][lang].format(
                index=i + 1,
                direction=order.get("direction", "-"),
                weight=order.get("weight", "0") + " кг",
                volume=order.get("volume", "0") + " м³",
                date=order.get("date", "-").split(" ")[0],
                status=order.get("status", "-"),
                track_info=order.get("track_info", translations["in_processing"][lang]),
                price=order.get("price", "0.00 USD"),
            )
            order_details.append(order_info)

        response_text = header + "\n" + "\n---\n".join(order_details)

    try:
        await callback_query.message.edit_text(
            response_text,
            reply_markup=get_menu_only_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
    except TelegramBadRequest:
        pass


# -----------------------------------------------------------------
# --- ПРОФИЛЬ (ИСПРАВЛЕНО РАНЕЕ) ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "menu_profile")
async def show_profile_info(callback_query: CallbackQuery):

    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()
    await callback_query.message.bot.send_chat_action(callback_query.message.chat.id, "typing")

    user_profile = await get_user_profile(user_id)
    loyalty = await get_user_loyalty_card(user_id)

    # Если кода нет — назначаем прямо сейчас (для старых пользователей)
    from services.user_code import get_user_code, assign_user_code
    user_code = user_profile.get("user_code") if user_profile else None
    if not user_code:
        user_code = await assign_user_code(user_id)

    code_line = f"\n🏷 **Ваш код:** `{user_code}`" if user_code else ""

    profile_text = translations["profile_info"][lang].format(
        full_name=user_profile.get("full_name", "-") if user_profile else "-",
        phone_number=user_profile.get("phone_number", "-") if user_profile else "-",
        user_id=user_id,
    ) + code_line

    msg = translations["messages"][lang]
    level = str(loyalty.get("level", "starter"))
    issued_count = int(loyalty.get("issued_count", 0))
    next_level = loyalty.get("next_level")
    remaining = int(loyalty.get("remaining_to_next", 0))

    level_names = {
        "starter": msg.get("loyalty_level_starter", "Starter"),
        "bronze": msg.get("loyalty_level_bronze", "Bronze"),
        "silver": msg.get("loyalty_level_silver", "Silver"),
        "gold": msg.get("loyalty_level_gold", "Gold"),
    }
    current_level_name = level_names.get(level, "Starter")
    next_level_name = level_names.get(str(next_level), msg.get("loyalty_level_max", "максимального уровня"))

    privileges_map = {
        "starter": msg.get("loyalty_privileges_starter", "• Базовый доступ к услугам"),
        "bronze": msg.get("loyalty_privileges_bronze", "• -5% на доп. услуги\n• Приоритет в акциях"),
        "silver": msg.get("loyalty_privileges_silver", "• -10% на доп. услуги\n• Приоритет поддержки"),
        "gold": msg.get("loyalty_privileges_gold", "• -15% на доп. услуги\n• Максимальный приоритет"),
    }
    privileges = privileges_map.get(level, privileges_map["starter"])

    if next_level:
        loyalty_block = msg.get(
            "loyalty_card_block",
            (
                "🎖 *Карточка лояльности*\n"
                "Уровень: *{level}*\n"
                "Выдано посылок: *{issued}*\n"
                "До уровня {next_level}: *{remaining}*\n\n"
                "*Привилегии:*\n{privileges}"
            ),
        ).format(
            level=current_level_name,
            issued=issued_count,
            next_level=next_level_name,
            remaining=remaining,
            privileges=privileges,
        )
    else:
        loyalty_block = msg.get(
            "loyalty_card_block_max",
            (
                "🎖 *Карточка лояльности*\n"
                "Уровень: *{level}*\n"
                "Выдано посылок: *{issued}*\n"
                "Вы достигли максимального уровня.\n\n"
                "*Привилегии:*\n{privileges}"
            ),
        ).format(
            level=current_level_name,
            issued=issued_count,
            privileges=privileges,
        )
    profile_text = f"{profile_text}\n\n{loyalty_block}"
    
    try:
        await callback_query.message.edit_text(
            profile_text,
            reply_markup=get_profile_inline_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
    except TelegramBadRequest:
        pass


# -----------------------------------------------------------------
# --- РЕФЕРАЛКА ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "menu_referral")
async def show_referral_info(callback_query: CallbackQuery):

    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()
    
    balance_kg = await get_bonus_kilograms(user_id)
    
    bot_username = (await callback_query.bot.get_me()).username 
    
    referral_code = f"ref{user_id}"
    referral_link = f"https://t.me/{bot_username}?start={referral_code}"
    
    referral_text = translations["referral_info"][lang].format(
        balance="{:.2f}".format(balance_kg),
        link=referral_link
    )
    
    try:
        await callback_query.message.edit_text(
            referral_text,
            reply_markup=get_referral_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
    except TelegramBadRequest:
        pass


# -----------------------------------------------------------------
# --- МОИ РЕФЕРАЛЫ ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "my_referrals")
async def show_my_referrals(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()
    
    referrals = await get_user_referrals(user_id)
    
    if not referrals:
        # Нет рефералов
        text = translations["messages"][lang].get(
            "no_referrals", 
            "👥 У вас пока нет рефералов.\n\nПригласите друзей по вашей реферальной ссылке, чтобы начать получать бонусы!"
        )
    else:
        # Формируем список рефералов
        text = translations["messages"][lang].get(
            "my_referrals_title",
            "👥 **Мои рефералы**\n\n"
        )
        
        total_bonus = 0
        bonus_label = translations["messages"][lang].get("referral_bonus_label", "💰 Бонусов:")
        orders_label = translations["messages"][lang].get("referral_orders_label", "📦 Заказов:")
        for idx, ref in enumerate(referrals, 1):
            total_bonus += ref["total_bonus"]
            text += f"**{idx}.** {ref['full_name']}\n"
            text += f"   {bonus_label} {ref['total_bonus']:.2f} кг\n"
            text += f"   {orders_label} {ref['count_orders']}\n\n"
        
        total_bonus_text = translations["messages"][lang].get(
            "total_referral_bonus",
            "**Всего бонусов от рефералов: {total_bonus:.2f} кг**"
        )
        text += total_bonus_text.format(total_bonus=total_bonus)
    
    try:
        await callback_query.message.edit_text(
            text,
            reply_markup=get_referral_keyboard(lang),
            parse_mode=ParseMode.MARKDOWN
        )
    except TelegramBadRequest:
        pass


# -----------------------------------------------------------------
# --- ИСТОРИЯ БОНУСОВ ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "bonus_history")
async def show_bonus_history(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()

    history = await get_bonus_history(user_id, limit=20)

    msg = translations["messages"][lang]
    if not history:
        empty_text = msg.get(
            "bonus_history_empty",
            "📜 У вас пока нет начисленных бонусов.",
        )
        empty_hint = msg.get(
            "bonus_history_empty_hint",
            "Приглашайте друзей по вашей ссылке — начисления появятся здесь.",
        )
        text = f"{empty_text}\n\n{empty_hint}"
        parse_mode = ParseMode.MARKDOWN
    else:
        text = "<b>📜 История начисленных бонусов</b>\n\n"
        for idx, item in enumerate(history, 1):
            date_str = (
                item["created_at"].strftime("%Y-%m-%d %H:%M")
                if item.get("created_at")
                else "—"
            )
            route = escape(str(item.get("route") or "—"))
            invited_name = escape(str(item.get("invited_name") or "—"))
            bonus = float(item.get("bonus", 0))
            weight = float(item.get("total_weight", 0))

            text += (
                f"<b>{idx}.</b> +{bonus:.2f} кг\n"
                f"   {escape(msg.get('bonus_history_friend_label', '👤 Друг:'))} {invited_name}\n"
                f"   {escape(msg.get('bonus_history_route_label', '🛣 Маршрут:'))} {route}\n"
                f"   {escape(msg.get('bonus_history_weight_label', '⚖️ Вес заказа:'))} {weight:.2f} кг\n"
                f"   {escape(msg.get('bonus_history_date_label', '🕒 Дата:'))} {escape(date_str)}\n\n"
            )
        parse_mode = ParseMode.HTML

    try:
        await callback_query.message.edit_text(
            text,
            reply_markup=get_referral_keyboard(lang),
            parse_mode=parse_mode,
        )
    except TelegramBadRequest:
        pass


# -----------------------------------------------------------------
# --- ДОП. УСЛУГИ ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "menu_services")
async def services_menu(callback_query: CallbackQuery, state: FSMContext):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()
    await state.clear()

    catalog = get_service_catalog(lang)
    title = translations["messages"][lang].get(
        "services_menu_title",
        "🧩 <b>Дополнительные услуги (склад Иу)</b>\n\nВыберите услугу:",
    )
    try:
        await callback_query.message.edit_text(
            title,
            reply_markup=get_services_menu_keyboard(lang, catalog),
            parse_mode=ParseMode.HTML,
        )
    except TelegramBadRequest:
        await callback_query.message.answer(
            title,
            reply_markup=get_services_menu_keyboard(lang, catalog),
            parse_mode=ParseMode.HTML,
        )


@menu_router.callback_query(F.data == "menu_services_rates")
async def services_rates(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()

    rates_text = translations["messages"][lang].get(
        "services_rates_text",
        (
            "💵 <b>Тарифы доп. услуг (склад Иу)</b>\n\n"
            "🛡 <b>Страховка:</b> 2% от стоимости, минимум 30 сомони\n"
            "📦 <b>Переупаковка:</b> от 25 сомони\n"
            "🔍 <b>Проверка соответствия:</b> 35 сомони (+15 за следующий товар)\n"
            "⚙️ <b>Проверка работоспособности:</b> от 50 сомони\n\n"
            "🎖 Скидки по лояльности:\n"
            "• Bronze: -5%\n"
            "• Silver: -10%\n"
            "• Gold: -15% (для страховки максимум -5%)\n\n"
            "⏱ Срок: 24–48 часов\n"
            "📸 Фото/видео-отчет: включен"
        ),
    )
    try:
        await callback_query.message.edit_text(
            rates_text,
            parse_mode=ParseMode.HTML,
            reply_markup=get_services_rates_keyboard(lang),
        )
    except TelegramBadRequest:
        await callback_query.message.answer(
            rates_text,
            parse_mode=ParseMode.HTML,
            reply_markup=get_services_rates_keyboard(lang),
        )


@menu_router.callback_query(F.data.startswith("service_pick_"))
async def services_pick(callback_query: CallbackQuery, state: FSMContext):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()

    service_key = callback_query.data.replace("service_pick_", "")
    item = get_service_item(service_key)
    if not item:
        return

    loyalty_level = await get_user_loyalty_level(user_id)
    discount_label = f"{int(calculate_service_price(service_key, loyalty_level)[1])}%"
    info_text = translations["messages"][lang].get(
        "services_selected_info",
        (
            "🧩 <b>{title}</b>\n\n"
            "{desc}\n\n"
            "💵 {pricing}\n"
            "🎖 Ваш уровень: <b>{level}</b>\n"
            "🏷 Скидка по уровню: <b>{discount}</b>\n"
            "📸 Фото/видео-отчет: <b>включен</b>\n"
            "⏱ Срок: <b>24–48 часов</b>\n\n"
            "Введите трек-номер для оформления заявки:"
        ),
    ).format(
        title=escape(_service_title(lang, service_key)),
        desc=escape(_service_desc(lang, service_key)),
        pricing=escape(_service_pricing(lang, service_key)),
        level=escape(loyalty_level_label(loyalty_level, lang)),
        discount=escape(discount_label),
    )

    await state.set_state(ServiceRequestStates.waiting_track_number)
    await state.update_data(service_key=service_key, loyalty_level=loyalty_level)
    await callback_query.message.edit_text(
        info_text,
        parse_mode=ParseMode.HTML,
        reply_markup=get_services_cancel_keyboard(lang),
    )


@menu_router.message(ServiceRequestStates.waiting_track_number, F.text)
async def services_track_input(message: Message, state: FSMContext):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)
    track_number = (message.text or "").strip()

    if len(track_number) < 3:
        await message.answer(
            translations["messages"][lang].get(
                "services_track_invalid",
                "❌ Неверный трек-номер. Введите корректный трек.",
            ),
            reply_markup=get_services_cancel_keyboard(lang),
        )
        return

    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT 1
                    FROM packages
                    WHERE user_id = :uid AND UPPER(TRIM(track_number)) = UPPER(TRIM(:track))
                    LIMIT 1
                    """
                ),
                {"uid": user_id, "track": track_number},
            )
        ).first()

    if not row:
        await message.answer(
            translations["messages"][lang].get(
                "services_track_not_found",
                "❌ Этот трек не найден в ваших посылках. Услуга доступна только с существующим треком.",
            ),
            reply_markup=get_services_cancel_keyboard(lang),
        )
        return

    data = await state.get_data()
    service_key = data.get("service_key")
    await state.update_data(track_number=track_number)

    if service_key == "insurance":
        await state.set_state(ServiceRequestStates.waiting_declared_value)
        await message.answer(
            translations["messages"][lang].get(
                "services_declared_value_prompt",
                "💰 Введите заявленную стоимость товара в сомони (только число):",
            ),
            reply_markup=get_services_cancel_keyboard(lang),
        )
        return

    await state.set_state(ServiceRequestStates.waiting_comment)
    await message.answer(
        translations["messages"][lang].get(
            "services_comment_prompt",
            "📝 Добавьте комментарий к заявке (или отправьте '-' чтобы пропустить):",
        ),
        reply_markup=get_services_cancel_keyboard(lang),
    )


@menu_router.message(ServiceRequestStates.waiting_declared_value, F.text)
async def services_declared_value_input(message: Message, state: FSMContext):
    lang = await get_user_language(message.from_user.id)
    raw = (message.text or "").replace(",", ".").strip()
    try:
        declared = float(raw)
    except ValueError:
        declared = 0.0
    if declared <= 0:
        await message.answer(
            translations["messages"][lang].get(
                "services_declared_value_invalid",
                "❌ Введите корректную сумму больше нуля.",
            ),
            reply_markup=get_services_cancel_keyboard(lang),
        )
        return
    await state.update_data(declared_value=declared)
    await state.set_state(ServiceRequestStates.waiting_comment)
    await message.answer(
        translations["messages"][lang].get(
            "services_comment_prompt",
            "📝 Добавьте комментарий к заявке (или отправьте '-' чтобы пропустить):",
        ),
        reply_markup=get_services_cancel_keyboard(lang),
    )


@menu_router.message(ServiceRequestStates.waiting_comment, F.text)
async def services_comment_input(message: Message, state: FSMContext):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)
    data = await state.get_data()

    service_key = data.get("service_key")
    track_number = data.get("track_number")
    loyalty_level = data.get("loyalty_level", "starter")
    declared_value = data.get("declared_value")
    comment_raw = (message.text or "").strip()
    comment = None if comment_raw == "-" else comment_raw[:500]

    if not service_key or not track_number:
        await state.clear()
        await message.answer(
            translations["messages"][lang].get("services_create_error", "❌ Ошибка создания заявки. Попробуйте снова."),
            reply_markup=get_menu_only_keyboard(lang),
        )
        return

    base_price, discount_percent, final_price = calculate_service_price(
        service_key=service_key,
        loyalty_level=loyalty_level,
        declared_value=float(declared_value) if declared_value is not None else None,
    )
    request_id = await create_service_request(
        user_id=user_id,
        track_number=track_number,
        service_key=service_key,
        loyalty_level=loyalty_level,
        base_price=base_price,
        discount_percent=discount_percent,
        final_price=final_price,
        declared_value=float(declared_value) if declared_value is not None else None,
        comment=comment,
    )
    await state.clear()

    success_text = translations["messages"][lang].get(
        "services_request_created",
        (
            "✅ <b>Заявка принята!</b>\n\n"
            "<b>№:</b> <code>{request_id}</code>\n"
            "<b>Услуга:</b> {service}\n"
            "<b>Трек:</b> <code>{track}</code>\n"
            "<b>Цена:</b> {final} сомони\n"
            "<b>Срок:</b> 24–48 часов\n"
            "<b>Фото/видео-отчет:</b> включен"
        ),
    ).format(
        request_id=request_id,
        service=escape(_service_title(lang, service_key)),
        track=escape(track_number),
        final=f"{final_price:.2f}",
    )
    await message.answer(success_text, parse_mode=ParseMode.HTML, reply_markup=get_menu_only_keyboard(lang))

    admin_note = (
        "🧩 <b>Новая заявка на доп. услугу</b>\n\n"
        f"<b>ID:</b> <code>#{request_id}</code>\n"
        f"<b>User ID:</b> <code>{user_id}</code>\n"
        f"<b>Услуга:</b> {escape(_service_title('ru', service_key))}\n"
        f"<b>Трек:</b> <code>{escape(track_number)}</code>\n"
        f"<b>Уровень:</b> {escape(loyalty_level)}\n"
        f"<b>База:</b> {base_price:.2f} сомони\n"
        f"<b>Скидка:</b> {discount_percent:.0f}%\n"
        f"<b>Итог:</b> <b>{final_price:.2f} сомони</b>\n"
        f"<b>Комментарий:</b> {escape(comment or '-')}\n\n"
        "<b>Чеклист отчета (Иу):</b>\n"
        "• Фото коробки и трек-этикетки\n"
        "• Фото товара и комплекта\n"
        "• Фото серийника/модели (если есть)\n"
        "• Короткое видео проверки (если применимо)\n"
        "• Статус заявки обновить в админке"
    )
    for admin_id in bot_admin_ids():
        await safe_send_message(bot=message.bot, chat_id=admin_id, text=admin_note, parse_mode="HTML")


# -----------------------------------------------------------------
# --- ЗАПРЕЩЁННЫЕ ТОВАРЫ ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "menu_prohibited")
async def prohibited_goods_handler(callback_query: CallbackQuery):

    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()

    try:
        await callback_query.message.edit_text(
            _get_prohibited_goods_unified(lang),
            reply_markup=get_menu_only_keyboard(lang),
            parse_mode='HTML'
        )
    except TelegramBadRequest:
        pass


# -----------------------------------------------------------------
# --- О НАС ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "menu_about_us")
async def about_us_handler(callback_query: CallbackQuery):

    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()
    
    try:
        await callback_query.message.edit_text(
            _get_about_us_unified(lang),
            reply_markup=get_menu_only_keyboard(lang),
            parse_mode=ParseMode.HTML
        )
    except TelegramBadRequest:
        pass


# -----------------------------------------------------------------
# --- ПОДДЕРЖКА ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "menu_support")
@menu_router.callback_query(F.data == "onboarding_menu_support")
async def support_handler_inline(callback_query: CallbackQuery):

    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()

    if callback_query.data == "onboarding_menu_support":
        await set_user_flag(user_id, "onboarding_seen", True)
    
    try:
        await callback_query.message.edit_text(
            translations["support"][lang],
            reply_markup=get_support_keyboard(lang)
        )
    except TelegramBadRequest:
        await callback_query.message.answer(
            translations["support"][lang],
            reply_markup=get_support_keyboard(lang)
        )


@menu_router.callback_query(F.data == "menu_support_faq")
async def support_faq_handler(callback_query: CallbackQuery):
    lang = await get_user_language(callback_query.from_user.id)
    await callback_query.answer()

    faq_text = translations["messages"][lang].get(
        "support_faq_text",
        (
            "<b>❓ Часто задаваемые вопросы</b>\n\n"
            "<b>1) Как добавить трек-номер?</b>\n"
            "Откройте «Мои трек-номера» → «Добавить трек-номер».\n\n"
            "<b>2) Где смотреть статус посылки?</b>\n"
            "В разделе «Мои трек-номера» в списке треков.\n\n"
            "<b>3) Когда начисляются бонусы?</b>\n"
            "После выдачи посылки приглашенному другу в ПВЗ.\n\n"
            "<b>4) Как связаться с поддержкой?</b>\n"
            "Напишите в Telegram: @droptj_support."
        ),
    )

    try:
        await callback_query.message.edit_text(
            faq_text,
            reply_markup=get_support_keyboard(lang, in_faq=True),
            parse_mode=ParseMode.HTML,
        )
    except TelegramBadRequest:
        await callback_query.message.answer(
            faq_text,
            reply_markup=get_support_keyboard(lang, in_faq=True),
            parse_mode=ParseMode.HTML,
        )


@menu_router.callback_query(F.data.in_(["onboarding_menu", "onboarding_done"]))
async def onboarding_done_handler(callback_query: CallbackQuery, state: FSMContext, bot: Bot):
    """Закрывает онбординг, помечает как просмотренный, открывает меню."""
    await callback_query.answer()
    user_id = callback_query.from_user.id
    await set_user_flag(user_id, "onboarding_seen", True)
    await cmd_menu(callback_query, state, bot)


# -----------------------------------------------------------------
# --- СМЕНА ЯЗЫКА ---
# -----------------------------------------------------------------
@menu_router.callback_query(F.data == "menu_change_lang")
async def change_lang_handler_inline(callback_query: CallbackQuery):

    await callback_query.answer()
    
    lang = await get_user_language(callback_query.from_user.id)
    try:
        await callback_query.message.edit_text(
            translations["choose_lang"][lang],
            reply_markup=get_language_inline_keyboard()
        )
    except TelegramBadRequest:
        pass

# -----------------------------------------------------------------
# --- 🟢 2. НАСТРОЙКИ (ОБНОВЛЕННЫЙ ХЕНДЛЕР) ---
# -----------------------------------------------------------------

@menu_router.callback_query(F.data == "menu_settings")
async def open_settings(callback_query: CallbackQuery):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)

    await callback_query.answer()

    text = translations["settings"][lang].get("settings_intro_less", "⚙️ Настройки:")
    keyboard = get_parcel_settings_keyboard(lang)
    
    try:
        await callback_query.message.edit_text(
            text,
            reply_markup=keyboard
        )
    except TelegramBadRequest:
        # Если сообщение не изменилось (например, текст идентичен), просто проигнорируем ошибку
        pass

# -----------------------------------------------------------------
# --- 🟢 3. ХЕНДЛЕРЫ ОБНОВЛЕНИЯ ПРОФИЛЯ (ФИО, ТЕЛЕФОН, ПВЗ) ---
# -----------------------------------------------------------------

# --- ИЗМЕНЕНИЕ ФИО: СТАРТ ---
@menu_router.callback_query(F.data == "change_fio_start")
async def change_fio_start(callback_query: CallbackQuery, state: FSMContext):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()

    await state.set_state(UpdateStates.waiting_for_new_fio)
    
    await callback_query.message.edit_text(
        translations["settings"][lang].get("prompt_new_fio", "✍️ Введите новое ФИО:")
    )

# --- ИЗМЕНЕНИЕ ФИО: ОБРАБОТКА ---
@menu_router.message(UpdateStates.waiting_for_new_fio)
async def process_new_fio(message: Message, state: FSMContext, bot: Bot):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)
    new_fio = message.text.strip()

    await update_user_full_name(user_id, new_fio)
    await state.clear()

    await message.answer(
        translations["settings"][lang].get("fio_updated_short", "✅ Готово! ФИО обновлено.")
    )
    await cmd_menu(message, state, bot)

# --- ИЗМЕНЕНИЕ ТЕЛЕФОНА: СТАРТ ---
@menu_router.callback_query(F.data == "change_phone_start")
async def change_phone_start(callback_query: CallbackQuery, state: FSMContext):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()

    await state.set_state(UpdateStates.waiting_for_new_phone)
    
    await callback_query.message.edit_text(
        translations["settings"][lang].get("prompt_new_phone", "📞 Введите новый номер телефона:")
    )

# --- ИЗМЕНЕНИЕ ТЕЛЕФОНА: ОБРАБОТКА ---
@menu_router.message(UpdateStates.waiting_for_new_phone)
async def process_new_phone(message: Message, state: FSMContext, bot: Bot):
    user_id = message.from_user.id
    lang = await get_user_language(user_id)
    new_phone = message.text.strip()

    await update_user_phone(user_id, new_phone)
    await state.clear()

    await message.answer(
        translations["settings"][lang].get("phone_updated_short", "✅ Готово! Телефон обновлён.")
    )
    await cmd_menu(message, state, bot)

# --- ИЗМЕНЕНИЕ ПВЗ: СТАРТ ---
@menu_router.callback_query(F.data == "change_pvz_start")
async def change_pvz_start(callback_query: CallbackQuery, state: FSMContext):
    user_id = callback_query.from_user.id
    lang = await get_user_language(user_id)
    await callback_query.answer()

    user_profile = await get_user_profile(user_id)
    if user_profile:
        await state.update_data(
            full_name=user_profile.get("full_name"),
            phone_number=user_profile.get("phone_number"),
            cargo_category="cargo_less",
            lang=lang,
        )

    # Переходим в состояние выбора ПВЗ, которое используется в регистрации
    await state.set_state(RegStates.choose_pvz) 
    
    await callback_query.message.edit_text(
        translations["messages"][lang].get("prompt_choose_pvz", "📍 Выберите ближайший ПВЗ:"),
        reply_markup=get_pvz_choose_keyboard(lang) 
    )



# -----------------------------------------------------------------
# --- 🟢 4. АДМИНИСТРАТИВНАЯ ОБЕРТКА ДЛЯ ВОЗВРАТА В МЕНЮ ---
# -----------------------------------------------------------------

# Примечание: Эта функция нужна для импорта в handlers/admin.py
async def show_user_menu(message: Message, state: FSMContext, bot: Bot):
    """
    Обертка, которая вызывается из handlers/admin.py
    для возврата пользователя из админ-панели в основное меню.
    """
    await cmd_menu(message, state, bot)