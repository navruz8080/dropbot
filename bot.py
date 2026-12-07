import asyncio
import os
import sys
import ssl
import certifi

# Принудительно UTF-8 для вывода в консоль (Windows)
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from dotenv import load_dotenv

# Патч SSL: принудительно используем certifi-сертификаты вместо системных
os.environ["SSL_CERT_FILE"] = certifi.where()
os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()
_orig_ssl_ctx = ssl.create_default_context
def _patched_ssl_ctx(purpose=ssl.Purpose.SERVER_AUTH, *, cafile=None, capath=None, cadata=None):
    if cafile is None and capath is None and cadata is None:
        cafile = certifi.where()
    return _orig_ssl_ctx(purpose, cafile=cafile, capath=capath, cadata=cadata)
ssl.create_default_context = _patched_ssl_ctx

# Настройка политики событий для Windows (если используется)
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.types import MenuButtonWebApp, WebAppInfo

# --- Импорты сервисов и БД ---
import database.models # <--- КЛЮЧЕВОЕ ИСПРАВЛЕНИЕ: Гарантирует, что модели SQLAlchemy загружены
from services.bonuses import start_bonus_check_loop
from services.invite_widget import start_invite_widget_loop
from services.links_widget import start_links_widget_loop
from services.package_notifications import (
    ensure_package_schema_columns,
    listen_package_status,
    start_package_notifications_loop,
)
from database.db import init_db
from middlewares.db import DbSessionMiddleware
from middlewares.visits import VisitMiddleware
from services.user_visits import ensure_user_visits_table

# --- Импорт роутеров ---
from handlers.start import start_router
from handlers.menu import menu_router
# from handlers.calculator import calculator_router  # отключён до полноценного запуска
from handlers.admin import admin_router
import handlers.admin_batch_intake  # noqa: F401 — регистрирует хендлеры на admin_router
from handlers.registration import registration_router
from handlers.order_placement import order_router
from handlers.tracks import tracks_router
from handlers.packages import packages_router
from handlers.reviews import reviews_router
from handlers.giveaway import giveaway_router, init_giveaway
from handlers.forum import forum_router
from handlers.parcel_widget import parcel_widget_router


# ----------------------------------------------------------------------------------
# 💥 СЛОВАРЬ ПЕРЕВОДОВ (Оставлен без изменений, т.к. он корректен)
# ----------------------------------------------------------------------------------
translations = {
    "choose_lang": {
        "ru": "Выберите язык для продолжения 🌐",
        "tj": "Барои идома забонро интихоб кунед 🌐",
        "uz": "Давом этиш учун тилни танланг 🌐"
    },
    "start": {
        "ru": "Добро пожаловать в Drop Logistics! 🚛\n\nВыберите действие ниже 👇",
        "tj": "Хуш омадед ба Drop Logistics! 🚛\n\nҚисмати лозимаро интихоб кунед 👇",
        "uz": "Drop Logistics'га хуш келибсиз! 🚛\n\nКерақли бўлимни танланг 👇"
    },
    "calc_bonus_applied": {
        "ru": "Вам применена скидка в размере {bonus_units} бонусных кг по тарифу заказа. Цена до скидки: {original_price} USD.",
        "tj": "Барои шумо тахфифи {bonus_units} кг бонусӣ аз рӯи тарифи фармоиш татбиқ карда шуд. Нархи пеш аз тахфиф: {original_price} USD.",
        "uz": "Сизга буюртма тарифи бўйича {bonus_units} кг бонус чегирма қўлланилди. Чегирмадан олдинги нарх: {original_price} USD."
    },

    "menu_buttons": {
    "ru": [
        "📦 Рассчитать доставку", 
        "📋 Мои заказы", 
        "🎁 Реферальная программа", 
        "❓ Запрещенные товары", 
        "ℹ️ О нас", 
        "💬 Поддержка", 
        "⚙️ Настройки", 
        "👤 Мой профиль" 
    ],
    "tj": [
        "📦 Ҳисоб кардани интиқол", 
        "📋 Фармоишҳои ман", 
        "🎁 Барномаи бонусӣ", 
        "❓ Молҳои манъшуда", 
        "ℹ️ Дар бораи мо", 
        "💬 Дастгирӣ", 
        "⚙️ Танзимотҳо", 
        "👤 Профили ман" 
    ],
    "uz": [
        "📦 Етказиб беришни ҳисоблаш", 
        "📋 Менинг буюртмаларим", 
        "🎁 Бонус дастури", 
        "❓ Тақиқланган товарлар", 
        "ℹ️ Биз ҳақимизда", 
        "💬 Ёрдам", 
        "⚙️ Созламалар", 
        "👤 Менинг профилим" 
    ]
},

    "routes_from": {
        "ru": ["🇨🇳 Китай (Урумчи)", "🇨🇳 Китай (Иу)", "🇰🇿 Казахстан (Шымкент)", "🇺🇿 Узбекистан (Ташкент)"],
        "tj": ["🇨🇳 Хитой (Ӯрумчӣ)", "🇨🇳 Хитой (Иу)", "🇰🇿 Қазоқистон (Шымкент)", "🇺🇿 Ӯзбекистон (Тошкент)"],
        "uz": ["🇨🇳 Хитой (Урумчи)", "🇨🇳 Хитой (Йиwу)", "🇰🇿 Қозоғистон (Чимкент)", "🇺🇿 Ўзбекистон (Тошкент)"]
    },
    "routes_to": {
        "ru": ["🇹🇯 Душанбе", "🇹🇯 Худжанд"],
        "tj": ["🇹🇯 Душанбе", "🇹🇯 Хуҷанд"],
        "uz": ["🇹🇯 Душанбе", "🇹🇯 Хўжанд"]
    },

    "support": {
        "ru": "💬 Telegram: @droptj_support",
        "tj": "💬 Телеграм: @droptj_support",
        "uz": "💬 Телеграм: @droptj_support"
    },

    "profile_info": {
        "ru": "**👤 Ваш профиль в Drop Logistics**\n\n**Имя:** {full_name}\n**Телефон:** {phone_number}\n**Ваш ID:** `{user_id}`\n\n---\n\n🎁 **Бонусы (Реферальная программа):**\nУ вас **{balance} кг** бонусных килограммов.\nПригласите друга, используя вашу ссылку:\n`{link}`\n\n_Когда ваш друг получит посылку в ПВЗ, вам будет начислено **5% от веса посылки** в виде бонусных килограммов. Бонусы начисляются автоматически при выдаче посылки работником ПВЗ._",
        "uz": "**👤 Менинг профилим Drop Logisticsда**\n\n**Исм:** {full_name}\n**Телефон:** {phone_number}\n**Сизнинг ИД:** `{user_id}`\n\n---\n\n🎁 **Бонуслар (Реферал дастури):**\nСизда **{balance} кг** бонус килограмм бор.\nДўстингизни қуйидаги ҳавола орқали таклиф қилинг:\n`{link}`\n\n_Дўстингиз ПВПда юкни олганда, сизга юк оғирлигининг **5% и** бонус килограммларида берилади. Бонуслар ПВП ходими томонидан юк берилганда автоматик равишда ҳисобланади._",
        "tj": "**👤 Профили шумо дар Drop Logistics**\n\n**Ном:** {full_name}\n**Телефон:** {phone_number}\n**ID-и шумо:** `{user_id}`\n\n---\n\n🎁 **Бонусҳо (Барномаи рефералӣ):**\nШумо **{balance} кг** килограмми бонусӣ доред.\nДӯстатонро бо истифода аз истиноди худ даъват кунед:\n`{link}`\n\n_Вақте ки дӯсти шумо дар ПВЗ борро гирад, ба шумо **5% аз вазни бор** дар шакли килограмми бонусӣ дода мешавад. Бонусҳо вақте ки корманди ПВЗ борро медиҳад, ба таври худкор ҳисоб карда мешаванд._"
    },

    "registration_pvz_choose": {
        "ru": "📍 Пожалуйста, выберите ближайший пункт выдачи (ПВЗ) из списка ниже:",
        "tj": "📍 Лутфан, наздиктарин нуқтаи қабули борро (ПВЗ)-ро аз рӯйхати зер интихоб кунед:",
        "uz": "📍 Илтимос, қуйидаги рўйхатдан ўзингизга яқин бўлган қабул қилиш пунктини (ПВП) танланг:",
    },
    
    "settings": {
        "ru": {
            "settings_intro_less": "⚙️ Настройки посылки:",
            "settings_intro_more": "⚙️ Настройки груза:",
            "prompt_new_fio": "✍️ Введите новое ФИО:",
            "fio_updated": "✅ ФИО успешно обновлено!",
            "prompt_new_phone": "📞 Введите новый номер телефона:",
            "phone_updated": "✅ Телефон успешно обновлен!"
        },
        "tj": {
            "settings_intro_less": "⚙️ Танзимоти посилка:",
            "settings_intro_more": "⚙️ Танзимоти бор:",
            "prompt_new_fio": "✍️ Номи пурраро (ФИО) ворид кунед:",
            "fio_updated": "✅ ФИО бомуваффақият нав карда шуд!",
            "prompt_new_phone": "📞 Рақами нави телефонро ворид кунед:",
            "phone_updated": "✅ Телефон бомуваффақият нав карда шуд!"
        },
        "uz": {
            "settings_intro_less": "⚙️ **Пакет созламалари**:",
            "settings_intro_more": "⚙️ **Юк созламалари**:",
            "prompt_new_fio": "✍️ **Янги Тўлиқ исмингизни (Ф.И.О.) киритинг**:",
            "fio_updated": "✅ **Ф.И.О. муваффақиятли янгиланди**!",
            "prompt_new_phone": "📞 **Янги телефон рақамини киритинг**:",
            "phone_updated": "✅ **Телефон муваффақиятли янгиланди**!"
        }
    },

    "referral_details": {
        "ru": "🎁 **Ваша реферальная программа**\n\nПригласите друга! Когда ваш друг получит посылку в ПВЗ, вам будет начислено **5% от веса посылки** в виде бонусных килограммов.\n\n💡 Бонусы начисляются автоматически при выдаче посылки работником ПВЗ.\n\n🔗 **Ваша реферальная ссылка:**\n`{link}`\n\n⚖️ **Ваш текущий бонусный баланс:**\n**{balance} кг**",
        "uz": "🎁 **Сизнинг реферал дастурингиз**\n\nДўстингизни таклиф қилинг! Дўстингиз ПВПда юкни олганда, сизга юк оғирлигининг **5% и** бонус килограммларида берилади.\n\n💡 Бонуслар ПВП ходими томонидан юк берилганда автоматик равишда ҳисобланади.\n\n🔗 **Сизнинг реферал ҳаволангиз:**\n`{link}`\n\n⚖️ **Сизнинг жорий бонус балансингиз:**\n**{balance} кг**",
        "tj": "🎁 **Барномаи рефералии шумо**\n\nДӯстатонро даъват кунед! Вақте ки дӯсти шумо дар ПВЗ борро гирад, ба шумо **5% аз вазни бор** дар шакли килограмми бонусӣ дода мешавад.\n\n💡 Бонусҳо вақте ки корманди ПВЗ борро медиҳад, ба таври худкор ҳисоб карда мешаванд.\n\n🔗 **Истиноди рефералии шумо:**\n`{link}`\n\n⚖️ **Баланси бонусии ҳозираи шумо:**\n**{balance} кг**"
    },

    "buttons": {
        "ru": {
            "back": "⬅️ Назад",
            "menu": "🏠 Меню",
            "menu_calc": "📦 Рассчитать доставку",
            "menu_support": "💬 Поддержка",
            "menu_lang": "🌐 Сменить язык",
            "confirm_dimensions": "✅ Подтвердить и продолжить",
            "edit_dimensions": "📝 Изменить размеры",
            "confirm_data": "✅ Подтвердить данные",
            "confirm_final": "✅ Подтвердить заказ",
            "debit_bonus": "🎁 Списать бонусные кг",
            "skip_debit": "➡️ Продолжить без списания",
            "confirm_final_inline": "✅ Подтвердить заказ",
            "enter_track_number": "🔗 Добавить трек-номер",
            "cancel_order": "❌ Отменить заказ",
            "start_order": "✅ Оформить заказ",
            "back_to_menu": "🏠 Вернуться в меню", 
            "menu_settings": "⚙️ Настройки"
        },
        "tj": {
            "back": "⬅️ Бозгашт",
            "menu": "🏠 Менюи асосӣ",
            "menu_calc": "📦 Ҳисоб кардани интиқол",
            "menu_support": "💬 Дастгирӣ",
            "menu_lang": "🌐 Иваз кардани забон",
            "confirm_dimensions": "✅ Тасдиқ ва идома додан",
            "edit_dimensions": "📝 Тағйир додани андозаҳо",
            "confirm_data": "✅ Маълумотро тасдиқ кардан",
            "confirm_final": "✅ Фармоишро тасдиқ кардан",
            "debit_bonus": "🎁 Килограмми бонусиро списат",
            "skip_debit": "➡️ Бе списат идома додан",
            "confirm_final_inline": "✅ Фармоишро тасдиқ кардан",
            "enter_track_number": "🔗 Илова кардани трек-рақам",
            "cancel_order": "❌ Фармоишро бекор кардан",
            "start_order": "✅ Фармоиш додан",
            "back_to_menu": "🏠 Бозгашт ба меню",
            "menu_settings": "⚙️ Танзимотҳо"
        },
        "uz": {
            "back": "⬅️ Орқага",
            "menu": "🏠 Меню",
            "menu_calc": "📦 Етказиб беришни ҳисоблаш",
            "menu_support": "💬 Ёрдам",
            "menu_lang": "🌐 Тилни ўзгартириш",
            "confirm_dimensions": "✅ Тасдиқлаш ва давом этиш",
            "edit_dimensions": "📝 Ўлчамларни ўзгартириш",
            "confirm_data": "✅ Маълумотларни тасдиқлаш",
            "confirm_final": "✅ Буюртмани тасдиқлаш",
            "debit_bonus": "🎁 Бонус кг ни ҳисобдан чиқариш",
            "skip_debit": "➡️ Ҳисобдан чиқармасдан давом этиш",
            "confirm_final_inline": "✅ Буюртмани тасдиқлаш",
            "enter_track_number": "🔗 Трек-рақам қўшиш",
            "cancel_order": "❌ Буюртмани бекор қилиш",
            "start_order": "✅ Буюртма бериш",
            "back_to_menu": "🏠 Менюга қайтиш",
            "menu_settings": "⚙️ Созламалар"
        }
    },

    "messages": {
        "ru": {
            "calc_intro": "📦 Выберите страну отправления:",
            "calc_intro_to": "➡️ Выберите пункт назначения:",
            "order_status": "Введите параметры груза.",
            "calc_result": "💰 Примерная стоимость доставки по маршруту {route}: {price}$.",
            "calc_result_full": "📝 **Результат расчета:**\n\nМаршрут: {route}\n\n💵 Расчетная стоимость: {price}$",
            "bonus_available_calc": "🎁 На вашем балансе {current_bonus} кг бонусных килограммов.\nОформите заказ, чтобы применить их!",
            "error": "Произошла ошибка, попробуйте снова.",
            "error_route_select": "Пожалуйста, выберите маршрут из предложенного списка.",
            "error_invalid_number": "⚠️ Введите корректное числовое значение (например, 61 или 20.5).",
            "prompt_length": "📦 Введите ДЛИНУ товара в сантиметрах (СМ):",
            "prompt_width": "↔️ Введите ШИРИНУ товара в сантиметрах (СМ):",
            "prompt_height": "↕️ Введите ВЫСОТУ товара в сантиметрах (СМ):",
            "prompt_weight_item": "⚖️ Введите ВЕС ОДНОЙ штуки товара в килограммах (КГ):",
            "prompt_quantity": "🔢 Введите ОБЩЕЕ КОЛИЧЕСТВО штук (только целое число):",
            "confirm_dimensions": "Вы указали следующие габариты/размеры груза:\n\n**{dimensions}**\n\nВсе верно? Или хотите внести изменения?",
            "re_enter_dimensions": "Понял. Введите габариты груза заново (например: *200x150x100 см, вес 150 кг*).",
            "order_sent_manager": "✅ Ваша заявка передана менеджеру!\n\nОн свяжется с вами в ближайшее время для уточнения деталей. Спасибо!",
            "prompt_full_name": "👤 Введите ваше ФИО (или как к вам обращаться):",
            "prompt_phone": "📞 Введите ваш контактный телефон (например: *+992927778899*):",
            "prompt_phone_button": "📞 Отправить мой номер телефона",
            "error_invalid_name": "⚠️ Имя должно содержать от 3 до 100 символов. Пожалуйста, введите корректное имя.",
            "error_invalid_phone": "⚠️ Введите корректный номер телефона (минимум 7 цифр, с префиксом или без).",
            "enter_track_number": "🔗 Пожалуйста, отправьте трек-номер, который вы получили от продавца:",
            "enter_description": "📝 Отлично! Теперь укажите краткое описание товара (например: 'Синие кроссовки Adidas' или 'Два зимних пуховика').",

            "registration_summary": "📝 **Финальная проверка данных профиля:**\n\n**Контактные данные:**\n👤 ФИО: {full_name}\n📞 Телефон: {phone}",
            "registration_final_success": "🎉 **Регистрация успешно завершена!**\n\nВаш профиль сохранен.\n\nТеперь вы можете перейти к **Меню** для оформления заявки на груз, расчета стоимости или проверки бонусов. Спасибо за выбор Drop Logistics!",

            "order_summary": "📝 **Финальная проверка заказа:**\n\n**Маршрут:** {route}\n**Габариты:** {dimensions} (Объем: {total_volume} м³, Вес: {total_weight} кг)\n**Расчетная цена:** {price}$\n\n**Контактные данные:**\n👤 ФИО: {full_name}\n📞 Телефон: {phone}\n\nНажмите '✅ Подтвердить заказ' для отправки заявки менеджеру.",
            "order_final_success": "🥳 Заказ успешно оформлен!\n\nМенеджер получил вашу заявку и свяжется с вами в ближайшее время для уточнения деталей. Спасибо за выбор Drop Logistics!",
            "manager_new_order_simple": "🔔 НОВЫЙ БЫСТРЫЙ ЗАКАЗ\n\n🧑‍💻 **Клиент (Telegram):** {first_name} {username}\n👤 **ФИО:** {full_name}\n📞 **Телефон:** {phone}\n\n📦 **ДЕТАЛИ ЗАКАЗА:**\n**Маршрут:** {route_name}\n**Габариты:** {dimensions} (Объем: {total_volume} м³, Вес: {total_weight} кг)\n**💵 Цена:** {price}$",

            "menu_prompt": "Выберите следующее действие в **Меню**:",
            "order_cancelled": "❌ Заказ отменен. Вы можете начать новый расчет.",
            "bonus_debit_prompt": "У вас *{current_bonus:.2f} кг* бонусов. Вы можете списать до *{max_usable:.2f} кг* в этом заказе. Хотите списать?",
            "no_bonus_available": "ℹ️ У вас нет доступных бонусов для списания или они не покрывают минимальную сумму. Переходим к подтверждению.",
            "skip_debit_message": "Вы выбрали продолжить без списания бонусов.",
            "bonus_debited_success": "Бонусы успешно списаны! Обновленный расчет:",
            "original_price": "Исходная стоимость доставки",
            "debited_amount": "Списано бонусами",
            "final_price": "Финальная стоимость к оплате",
            "new_bonus_balance": "Ваш новый бонусный баланс",
            "bonus_debit_error": "❌ Произошла ошибка при списании бонусов. Попробуйте оформить заказ без скидки.",
            "confirmation_order": "Подтверждение заказа",
            "total_weight_label": "Общий вес груза",
            "confirm_instruction": "Нажмите кнопку 'Подтвердить заказ' ниже для оформления.",

            "notifications": {
                "bonus_credited": "🎁 Бонус начислен! Ваш друг оформил заказ, и Вам начислено {bonus} кг бонусных килограммов."
            }
        },
        "tj": {
            "calc_intro": "📦 Кишвари ирсолкунандаро интихоб кунед:",
            "calc_intro_to": "➡️ Макони расиданро интихоб кунед:",
            "order_status": "Параметрҳои борро ворид кунед.",
            "calc_result": "💰 Арзиши тахминии интиқол аз рӯи хатсайри {route}: {price}$.",
            "calc_result_full": "📝 **Натиҷаи ҳисоб:**\n\nХатсайр: {route}\n\n💵 Арзиши ҳисобшуда: {price}$",
            "bonus_available_calc": "🎁 Дар тавозуни шумо {current_bonus} кг килограмми бонусӣ мавҷуд аст.\nБарои татбиқи онҳо фармоиш диҳед!",
            "error": "Хатогӣ рух дод, лутфан бори дигар кӯшиш кунед.",
            "error_route_select": "Лутфан, хатсайрро аз рӯйхати пешниҳодшуда интихоб кунед.",
            "error_invalid_number": "⚠️ Арзиши рақамии дурустро ворид кунед (масалан, 61 ё 20.5).",
            "prompt_length": "📦 ДАРОЗИИ борро бо сантиметр (СМ) ворид кунед:",
            "prompt_width": "↔️ БАРИ борро бо сантиметр (СМ) ворид кунед:",
            "prompt_height": "↕️ БАЛАНДИИ борро бо сантиметр (СМ) ворид кунед:",
            "prompt_weight_item": "⚖️ ВАЗНИ як дона борро бо килограмм (КГ) ворид кунед:",
            "prompt_quantity": "🔢 МИҚДОРИ умумии донаҳоро ворид кунед (танҳо адади бутун):",
            "confirm_dimensions": "Шумо андозаҳои (габаритҳои) зерини борро нишон додед:\n\n**{dimensions}**\n\nҲамааш дуруст аст? Ё тағйирот ворид кардан мехоҳед?",
            "re_enter_dimensions": "Фаҳмидам. Андозаҳои борро аз нав ворид кунед (масалан: *200x150x100 см, вазн 150 кг*).",
            "order_sent_manager": "✅ Аризаи шумо ба менеҷер фиристода шуд!\n\nӮ ба наздикӣ барои муайян кардани тафсилот бо шумо дар тамос хоҳад шуд. Ташаккур!",
            "prompt_full_name": "👤 Номи пурраи худро (ё чӣ тавр ба шумо муроҷиат кардан) ворид кунед:",
            "prompt_phone": "📞 Рақами телефони худро ворид кунед (масалан: *+992927778899*):",
            "prompt_phone_button": "📞 Рақами телефони худро фиристед",
            "error_invalid_name": "⚠️ Ном бояд аз 3 то 100 аломат дошта бошад. Лутфан, номи дурустро ворид кунед.",
            "error_invalid_phone": "⚠️ Рақами телефони дурустро ворид кунед (ҳадди аққал 7 рақам, бо префикс ё бе он).",
            "enter_track_number": "🔗 Лутфан, рақами трекиро, ки аз фурӯшанда гирифтаед, ирсол намоед:",
            "enter_description": "📝 Хуб! Акнун тавсифи мухтасари молро нависед (масалан: 'Кроссовкаҳои кабуди Adidas' ё 'Ду куртаи зимистона').",
            "registration_summary": "📝 **Санҷиши ниҳоии маълумоти профил:**\n\n**Маълумоти тамос:**\n👤 Номи пурра: {full_name}\n📞 Телефон: {phone}",
            "registration_final_success": "🎉 **Бақайдгирӣ бомуваффақият анҷом ёфт!**\n\nПрофили шумо ҳифз карда шуд.\n\nҲоло шумо метавонед ба **Менюи асосӣ** гузаред, то дархост барои бор, ҳисоб кардани арзиш ё санҷидани бонусҳоро пешниҳод кунед. Ташаккур барои интихоби Drop Logistics!",

            "order_summary": "📝 **Санҷиши ниҳоии фармоиш:**\n\n**Хатсайр:** {route}\n**Андозаҳо (Габаритҳо):** {dimensions} (Ҳаҷм: {total_volume} м³, Вазн: {total_weight} кг)\n**Арзиши ҳисобшуда:** {price}$\n\n**Маълумоти тамос:**\n👤 Номи пурра: {full_name}\n📞 Телефон: {phone}\n\nБарои фиристодани дархост ба менеҷер '✅ Фармоишро тасдиқ кардан' -ро пахш кунед.",
            "order_final_success": "🥳 Фармоиш бомуваффақият қабул шуд!\n\nМенеҷер дархости шуморо гирифт ва ба наздикӣ барои муайян кардани тафсилот бо шумо тамос хоҳад гирифт. Ташаккур барои интихоби Drop Logistics!",
            "manager_new_order_simple": "🔔 ФАРМОИШИ ТЕЗУ НАВИ\n\n🧑‍💻 **Мизоҷ (Telegram):** {first_name} {username}\n👤 **Номи пурра:** {full_name}\n📞 **Телефон:** {phone}\n\n📦 **ТАФСИЛОТИ ФАРМОИШ:**\n**Хатсайр:** {route_name}\n**Габаритҳо:** {dimensions} (Ҳаҷм: {total_volume} м³, Вазн: {total_weight} кг)\n**💵 Нарх:** {price}$",

            "menu_prompt": "Амалиёти навбатиро дар **Менюи асосӣ** интихоб кунед:",
            "order_cancelled": "❌ Фармоиш бекор карда шуд. Шумо метавонед ҳисобкунии навро оғоз кунед.",
            "bonus_debit_prompt": "Шумо *{current_bonus:.2f} кг* бонус доред. Шумо метавонед дар ин фармоиш то *{max_usable:.2f} кг* списат кунед. Мехоҳед списат кунед?",
            "no_bonus_available": "ℹ️ Шумо барои списат бонуси дастрас надоред ё онҳо маблағи ҳадди ақалро намепӯшонанд. Ба тасдиқкунӣ мегузарем.",
            "skip_debit_message": "Шумо интихоб кардед, ки бе списати бонусҳо идома диҳед.",
            "bonus_debited_success": "Бонусҳо бомуваффақият списат шуданд! Ҳисобкунии нав:",
            "original_price": "Арзиши ибтидоии интиқол",
            "debited_amount": "Бо бонусҳо списат шуд",
            "final_price": "Арзиши ниҳоии пардохт",
            "new_bonus_balance": "Баланси нави бонусии шумо",
            "bonus_debit_error": "❌ Ҳангоми списати бонусҳо хатогӣ рух дод. Кӯшиш кунед, ки фармоишро бе тахфиф ба расмият дароред.",
            "confirmation_order": "Тасдиқ кардани фармоиш",
            "total_weight_label": "Вазни умумии бор",
            "confirm_instruction": "Барои ба расмият даровардан тугмаи 'Фармоишро тасдиқ кардан' -ро дар поён пахш кунед.",

            "notifications": {
                "bonus_credited": "🎁 Бонус ҳисоб шуд! Дӯсти Шумо фармоиш дод ва ба Шумо {bonus} кг килограмми бонусӣ илова шуд."
            }
        },
        "uz": {
            "calc_intro": "📦 Жўнатувчи мамлакатни танланг:",
            "calc_intro_to": "➡️ Манзилни танланг:",
            "order_status": "Юк параметрларини киритинг.",
            "calc_result": "💰 {route} маршрути бўйича тахминий етказиб бериш нархи: {price}$.",
            "calc_result_full": "📝 **Ҳисоблаш натижаси:**\n\nМаршрут: {route}\n\n💵 Ҳисобланган нарх: {price}$",
            "bonus_available_calc": "🎁 Балансингизда {current_bonus} кг бонус килограмм мавжуд.\nУларни қўллаш учун буюртма беринг!",
            "error": "Хатолик юз берди, илтимос қайта уриниб кўринг.",
            "error_route_select": "Илтимос, таклиф этилган рўйхатдан маршрутни танланг.",
            "error_invalid_number": "⚠️ Тўғри рақамли қийматни киритинг (масалан, 61 ёки 20.5).",
            "prompt_length": "📦 Товарнинг УЗУНЛИГИНИ сантиметрда (СМ) киритинг:",
            "prompt_width": "↔️ Товарнинг КЕНГЛИГИНИ сантиметрда (СМ) киритинг:",
            "prompt_height": "↕️ Товарнинг БАЛАНДЛИГИНИ сантиметрда (СМ) киритинг:",
            "prompt_weight_item": "⚖️ Бир дона товар оғирлигини килограммда (КГ) киритинг:",
            "prompt_quantity": "🔢 Умумий ДОНА СОНИНИ киритинг (фақат бутун сон):",
            "confirm_dimensions": "Сиз юкнинг қуйидаги ўлчамларини/габаритларини кўрсатдингиз:\n\n**{dimensions}**\n\nҲаммаси тўғрими? Ёки ўзгартириш киритмоқчимисиз?",
            "re_enter_dimensions": "Тушундим. Юкнинг ўлчамларини қайта киритинг (масалан: *200х150х100 см, оғирлиги 150 кг*).",
            "order_sent_manager": "✅ Сизнинг аризангиз менежерга юборилди!\n\nУ яқин вақт ичида тафсилотларни аниқлаш учун сиз билан боғланади. Раҳмат!",
            "prompt_full_name": "👤 Тўлиқ исмингизни киритинг (ёки сизга қандай мурожаат қилиш керак):",
            "prompt_phone": "📞 Контакт телефон рақамингизни киритинг (масалан: *+992927778899*):",
            "prompt_phone_button": "📞 Телефон рақамимни юбориш",
            "error_invalid_name": "⚠️ Исм 3 тадан 100 тагача белги бўлиши керак. Илтимос, тўғри исмни киритинг.",
            "error_invalid_phone": "⚠️ Тўғри телефон рақамини киритинг (камида 7 рақам, префикс билан ёки префикссиз).",
            "enter_track_number": "🔗 Илтимос, сотувчидан олган трек-рақамни юборинг:",
            "enter_description": "📝 Яхши! Энди товарнинг қисқача тавсифини киритинг (масалан: 'Кўк Adidas кроссовкаси' ёки 'Иккита қишки пуховик').",
            "registration_summary": "📝 **Профил маълумотларини якуний текшириш:**\n\n**Алоқа маълумотлари:**\n👤 Тўлиқ исм: {full_name}\n📞 Телефон: {phone}",
            "registration_final_success": "🎉 **Рўйхатдан ўтиш муваффақиятли якунланди!**\n\nСизнинг профилингиз сақланди.\n\nЭнди юк сўрови, нархни ҳисоблаш ёки бонусларни текшириш учун **Меню**га ўтишингиз мумкин. Drop Logistics'ни танлаганингиз учун раҳмат!",

            "order_summary": "📝 **Буюртмани якуний текшириш:**\n\n**Маршрут:** {route}\n**Ўлчамлар:** {dimensions} (Ҳажм: {total_volume} м³, Оғирлиги: {total_weight} кг)\n**Ҳисобланган нарх:** {price}$\n\n**Алоқа маълумотлари:**\n👤 Тўлиқ исм: {full_name}\n📞 Телефон: {phone}\n\nМенежерга сўров юбориш учун '✅ Буюртмани тасдиқлаш' тугмасини босинг.",
            "order_final_success": "🥳 Буюртма муваффақиятли расмийлаштирилди!\n\nМенежер сизнинг аризангизни олди ва яқин вақт ичида тафсилотларни аниқлаш учун сиз билан боғланади. Drop Logistics'ни танлаганингиз учун раҳмат!",
            "manager_new_order_simple": "🔔 ЯНГИ ТЕЗ БУЮРТМА\n\n🧑‍💻 **Мижоз (Телеграм):** {first_name} {username}\n👤 **Тўлиқ исм:** {full_name}\n📞 **Телефон:** {phone}\n\n📦 **БУЮРТМА ТАФСИЛОТЛАРИ:**\n**Маршрут:** {route_name}\n**Ўлчамлар:** {dimensions} (Ҳажм: {total_volume} м³, Оғирлиги: {total_weight} кг)\n**💵 Нарх:** {price}$",

            "menu_prompt": "Кейинги амални **Меню**да танланг:",
            "order_cancelled": "❌ Буюртма бекор қилинди. Янги ҳисоб-китобни бошлашингиз мумкин.",
            "bonus_debit_prompt": "Сизда *{current_bonus:.2f} кг* бонуслар бор. Ушбу буюртмада *{max_usable:.2f} кг* гача ҳисобдан чиқаришингиз мумкин. Ҳисобдан чиқаришни хоҳлайсизми?",
            "no_bonus_available": "ℹ️ Ҳисобдан чиқариш учун мавжуд бонусингиз йўқ ёки улар минимал суммамни қопламайди. Тасдиқлашга ўтамиз.",
            "skip_debit_message": "Сиз бонусларни ҳисобдан чиқармасдан давом этишни танладингиз.",
            "bonus_debited_success": "Бонуслар муваффақиятли ҳисобдан чиқарилди! Янгиланган ҳисоб-китоб:",
            "original_price": "Етказиб беришнинг дастлабки нархи",
            "debited_amount": "Бонуслар ҳисобидан чиқарилган",
            "final_price": "Тўлаш учун якуний нарх",
            "new_bonus_balance": "Сизнинг янги бонус балансингиз",
            "bonus_debit_error": "❌ Бонусларни ҳисобдан чиқаришда хатолик юз берди. Буюртмани чегирмасиз расмийлаштиришга ҳаракат қилинг.",
            "confirmation_order": "Буюртмани тасдиқлаш",
            "total_weight_label": "Юкнинг умумий оғирлиги",
            "confirm_instruction": "Расмийлаштириш учун пастдаги 'Буюртмани тасдиқлаш' тугмасини босинг.",

            "notifications": {
                "bonus_credited": "🎁 Бонус киритилди! Дўстингиз буюртма расмийлаштирди, ва Сизга {bonus} кг бонус килограмм киритилди."
            }
        }

    },

    "orders_no_orders": {
        "ru": "📋 **Мои заказы**\n\nУ вас пока нет оформленных заказов.",
        "tj": "📋 **Фармоишҳои ман**\n\nШумо то ҳол фармоиш надоред.",
        "uz": "📋 **Менинг буюртмаларим**\n\nСизда ҳозирча расмийлаштирилган буюртмалар йўқ."
    },
    "orders_list_header": {
        "ru": "📋 **Ваши последние заказы:**\n",
        "tj": "📋 **Фармоишҳои охирини шумо:**\n",
        "uz": "📋 **Сизнинг охирги буюртмаларингиз:**\n"
    },
    "orders_limit_warning": {
        "ru": "\n\n_Показаны только 10 последних заказов. Для просмотра всех заказов обратитесь к менеджеру._",
        "tj": "\n\n_Танҳо 10 фармоиши охирин нишон дода шудаанд. Барои дидани ҳамаи фармоишҳо ба менеҷер муроҷиат кунед._",
        "uz": "\n\n_Фақат охирги 10 та буюртма кўрсатилган. Барча буюртмаларни кўриш учун менежерга мурожаат қилинг._"
    },
    "order_detail_template": {
        "ru": "*{index}.* **{direction}** ({date})\n📦 **Вес:** {weight} | **Объем:** {volume}\n💵 **Цена:** {price}\n🚦 **Статус:** {status} \n🔗 **Трек-номер:** `{track_info}`",
        "tj": "*{index}.* **{direction}** ({date})\n📦 **Вазн:** {weight} | **Ҳаҷм:** {volume}\n💵 **Нарх:** {price}\n🚦 **Мақом:** {status}\n🔗 **Трек-рақам:** `{track_info}`",
        "uz": "*{index}.* **{direction}** ({date})\n📦 **Оғирлиги:** {weight} | **Ҳажми:** {volume}\n💵 **Нархи:** {price}\n🚦 **Ҳолати:** {status}\n🔗 **Трек-рақам:** `{track_info}`"
    },

    "general": {
        "n_a": {
            "ru": "Н/Д",
            "tj": "М/Д",
            "uz": "Н/А"
        },
        "in_progress": {
            "ru": "в процессе",
            "tj": "дар раванд",
            "uz": "жараёнда"
        }
    }
}
# ----------------------------------------------------------------------------------


load_dotenv(".env")
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN not set in .env")

MINI_APP_URL = (os.getenv("MINI_APP_URL") or "https://app.dropwork.work").rstrip("/")

TELEGRAM_API_BASE = (os.getenv("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")
_session = AiohttpSession(api=TelegramAPIServer.from_base(TELEGRAM_API_BASE))
bot = Bot(token=BOT_TOKEN, session=_session)
dp = Dispatcher()
print(f"🔗 Telegram API base: {TELEGRAM_API_BASE}")


# --- Регистрация роутеров (СКОРРЕКТИРОВАННЫЙ ПОРЯДОК) ---
dp.include_router(forum_router)
dp.include_router(parcel_widget_router)
dp.include_router(admin_router)
dp.include_router(start_router)
dp.include_router(registration_router)
# dp.include_router(calculator_router)  # отключён до полноценного запуска
dp.include_router(packages_router)
dp.include_router(order_router)
dp.include_router(tracks_router)
dp.include_router(reviews_router)
dp.include_router(giveaway_router)
dp.include_router(menu_router)
dp.update.middleware(DbSessionMiddleware())
dp.message.middleware(VisitMiddleware())
dp.callback_query.middleware(VisitMiddleware())


async def main():
    print("🚀 Drop Logistics bot starting...")

    # 💥 Инициализация PostgreSQL
    print("⏳ Создание SQL таблиц...")
    await init_db()
    await ensure_package_schema_columns()
    await ensure_user_visits_table()

    # 💥 ЗАПУСК ФОНОВОГО ЦИКЛА ПРОВЕРКИ БОНУСОВ (каждый час = 60 минут)
    # Используем bot и translations из глобальной области видимости
    # Обратите внимание: interval_minutes=60, но в вашем коде стоит interval_minutes * 15 (т.е. 900 секунд).
    await init_giveaway()
    # Ссылку на задачу нужно хранить: цикл событий держит её слабо, и сборщик
    # мусора гасит фоновый цикл сразу после старта.
    background_tasks = [
        asyncio.create_task(start_bonus_check_loop(bot, translations, interval_minutes=60)),
        asyncio.create_task(start_package_notifications_loop(bot, interval_minutes=5, pickup_reminder_days=3)),
        asyncio.create_task(listen_package_status(bot, pickup_reminder_days=3)),
        asyncio.create_task(start_invite_widget_loop(interval_minutes=30)),
        asyncio.create_task(start_links_widget_loop(interval_minutes=30)),
    ]
    
    # Retry-цикл: пробуем подключиться к Telegram до 10 раз
    for attempt in range(1, 11):
        try:
            await bot.delete_webhook(drop_pending_updates=False)
            print(f"✅ Подключение к Telegram установлено (попытка {attempt})")
            break
        except Exception as e:
            if attempt < 10:
                print(f"⚠️ Попытка {attempt}/10 не удалась: {e.__class__.__name__}. Повтор через 15 сек...")
                await asyncio.sleep(15)
            else:
                print("❌ Не удалось подключиться к Telegram после 10 попыток.")
                raise

    try:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="Открыть",
                web_app=WebAppInfo(url=MINI_APP_URL),
            )
        )
        print(f"📱 Кнопка у поля ввода: Mini App ({MINI_APP_URL})")
    except Exception as e:
        print(f"⚠️ Не удалось поставить кнопку Mini App: {e}")

    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        # Убедитесь, что все глобальные переменные (bot, dp, translations) определены
        # перед этим блоком, что в вашем случае так.
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot stopped by user.")