import gspread
import os
import sys 
from datetime import datetime
import asyncio
from typing import Any, Optional, Dict, List, Tuple

# --- КОНФИГУРАЦИЯ ---
CREDENTIALS_FILE = 'credentials.json'
SPREADSHEET_NAME = "Cargo365Plus Data" 
USERS_WORKSHEET_NAME = "Users" 
ORDERS_WORKSHEET_NAME = "Orders" 

# Глобальная переменная для клиента Google Sheets
gc = None

# --- КОНФИГУРАЦИЯ ПОВТОРНЫХ ПОПЫТОК ---
MAX_RETRIES = 5
INITIAL_DELAY_SECONDS = 1.5


# ------------------------------------
# 0. ВСПОМОГАТЕЛЬНАЯ ФУНКЦИЯ (RETRY LOGIC)
# ------------------------------------

async def gspread_retry_operation(func, *args, **kwargs):
    """
    Оборачивает любую операцию gspread в логику повторных попыток с экспоненциальной задержкой,
    используя asyncio.to_thread для выполнения блокирующих операций.
    """
    for attempt in range(MAX_RETRIES):
        try:
            # Используем asyncio.to_thread для выполнения блокирующей функции
            return await asyncio.to_thread(func, *args, **kwargs)
        # Обработка общих исключений (например, сетевые проблемы, не связанные напрямую с API)
        except Exception as e:
            error_message = str(e)
            if attempt < MAX_RETRIES - 1:
                delay = INITIAL_DELAY_SECONDS * (2 ** attempt) 
                # Проверяем, не является ли это gspread.exceptions.APIError, чтобы не дублировать логи
                if not isinstance(e, gspread.exceptions.APIError):
                    print(f"⚠️ Общая ошибка G-Sheets: {error_message}. Повторная попытка через {delay:.2f} сек. ({attempt + 1}/{MAX_RETRIES})")
                await asyncio.sleep(delay)
            else:
                print(f"❌ Критическая ошибка G-Sheets после {MAX_RETRIES} попыток: {e}")
                return None
        # Обработка специфических ошибок API (429 Rate Limit, 503 Service Unavailable, Timeout)
        except gspread.exceptions.APIError as e:
            error_message = str(e)
            if '503' in error_message or 'timeout' in error_message or '429' in error_message:
                if attempt < MAX_RETRIES - 1:
                    delay = INITIAL_DELAY_SECONDS * (2 ** attempt) 
                    print(f"⚠️ Ошибка G-Sheets (503/429/Timeout). Повторная попытка через {delay:.2f} сек. ({attempt + 1}/{MAX_RETRIES})")
                    await asyncio.sleep(delay) 
                else:
                    print(f"❌ Критическая ошибка G-Sheets после {MAX_RETRIES} попыток: {e}")
                    return None
            else:
                print(f"❌ Непредвиденная ошибка G-Sheets API: {e}")
                return None
    return None

# ------------------------------------
# 1. ФУНКЦИИ ИНИЦИАЛИЗАЦИИ И ПОЛУЧЕНИЯ ЛИСТА
# ------------------------------------

def init_google_sheets_client():
    """
    Авторизуется с помощью файла ключа и создает глобальный клиент gspread.
    """
    global gc
    
    if not os.path.exists(CREDENTIALS_FILE):
        print("❌ ОШИБКА: Файл 'credentials.json' не найден в корневой папке проекта.")
        return False
        
    try:
        # Инициализация клиента
        gc = gspread.service_account(filename=CREDENTIALS_FILE)
        print("✅ Google Sheets клиент успешно авторизован.")
        return True
    except Exception as e:
        print(f"❌ ОШИБКА АВТОРИЗАЦИИ Google Sheets: {e}")
        print("Проверьте, что файл 'credentials.json' не был изменен.")
        return False

def get_worksheet_by_name(spreadsheet_name: str, worksheet_name: str):
    """
    Открывает указанную таблицу и лист по имени.
    """
    if gc is None:
        # print("Клиент G-Sheets не инициализирован. Вызовите init_google_sheets_client() при старте.")
        return None
        
    try:
        sh = gc.open(spreadsheet_name)
        worksheet = sh.worksheet(worksheet_name)
        return worksheet
    
    except gspread.exceptions.SpreadsheetNotFound:
        print(f"❌ ОШИБКА G-SHEETS: Таблица '{spreadsheet_name}' не найдена. Проверьте имя и доступ.")
    except gspread.exceptions.WorksheetNotFound:
        print(f"❌ ОШИБКА G-SHEETS: Лист '{worksheet_name}' не найден.")
    except Exception as e:
        print(f"❌ Непредвиденная ошибка при работе с G-SHEETS: {e}")
    finally:
        pass
        
    return None

# ------------------------------------
# 2. ФУНКЦИИ ОБНОВЛЕНИЯ И ЗАПИСИ ДАННЫХ
# ------------------------------------

async def update_cell(ws: gspread.Worksheet, row: int, col: int, value: Any) -> bool:
    """Обновляет одну ячейку с логикой повторных попыток."""
    result = await gspread_retry_operation(ws.update_cell, row, col, value)
    return result is not None

async def append_user_data(user_id: int, full_name: str, phone_number: str, lang: str, pvz: str, cargo_category: str):
    """
    Записывает данные нового пользователя в лист 'Users'.
    """
    ws = get_worksheet_by_name(SPREADSHEET_NAME, USERS_WORKSHEET_NAME)
    
    if ws is None:
        print("❌ ОШИБКА: Не удалось открыть лист для записи данных пользователя.")
        return False
        
    # СООТВЕТСТВУЕТ СТРУКТУРЕ: 
    # A:ID, B:Имя, C:Телефон, D:Дата, E:Язык, F:Username, G:Баланс
    data_to_append = [
        user_id, 
        full_name, 
        phone_number,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
        lang,
        pvz, 
        cargo_category,
        # F: Username TG (пустая строка будет заполнена позже)
        '',
        # ❗ ИСПРАВЛЕНИЕ: G: БОНУСНЫЙ БАЛАНС (КГ)
        0.0 
    ]
    
    result = await gspread_retry_operation(ws.append_row, data_to_append)
    
    if result is not None:
        print(f"✅ Пользователь {user_id} ({full_name}) успешно записан в G-Sheets.")
        return True
    else:
        print(f"❌ Не удалось записать пользователя {user_id} после повторных попыток.")
        return False

async def append_order_data(user_id: int, data: dict, inviter_id: str = '', bonus_debited: float = 0.0): # ❗ ДОБАВЛЕН АРГУМЕНТ bonus_debited
    """
    Записывает данные нового заказа в лист 'Orders', включая данные о бонусах.
    """
    ws = get_worksheet_by_name(SPREADSHEET_NAME, ORDERS_WORKSHEET_NAME) 
    
    if ws is None:
        print("❌ ОШИБКА: Не удалось открыть лист для записи данных заказа.")
        return False
        
    # Получаем исходную и финальную цены (финальная - это calculated_price после списания)
    final_price = data.get('calculated_price', 0.0)
    # Используем initial_price, если она есть в FSM-данных (после расчета), 
    # иначе используем final_price (если бонусов не было или не списывали)
    initial_price = data.get('initial_price', final_price) 
    
    data_to_append = [
        # A: Telegram ID
        user_id, 
        # B: Имя клиента
        data.get('full_name', 'N/A'), 
        # C: Телефон
        data.get('phone_number', 'N/A'), 
        # D: Направление
        data.get('route_name', 'N/A'), 
        # E: Объем (м³)
        data.get('total_volume', 0), 
        # F: Общий Вес (кг)
        data.get('total_weight', 0), 
        # G: Дата заказа
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
        # H: Подтверждение менеджера
        "В ожидании", 
        # I: Текущий Статус
        "В ожидании", 
        # J: Трек-номер
        '', 
        # K: Реферал ID (Inviter)
        inviter_id, 
        # L: Бонус Начислен?
        'Нет', 
        # M: Исходная Цена (до списания бонусов)
        initial_price, # ❗ НОВОЕ/СКОРРЕКТИРОВАННОЕ ПОЛЕ
        # N: Списано бонусов (кг)
        bonus_debited, # ❗ НОВОЕ ПОЛЕ
        # O: Финальная Цена (к оплате)
        final_price, # ❗ СКОРРЕКТИРОВАННОЕ ПОЛЕ
        # P: БОНУС НАЧИСЛЕН (БОТОМ)?
        '' # СТРОГО ПУСТО, чтобы сигнализировать о необработанном ботом заказе
    ]
    
    # ⚠️ ВНИМАНИЕ: Проверьте, что структура вашей таблицы Orders соответствует новой логике.
    # Если вы добавили 2 новых колонки (Исходная цена и Списано бонусов), 
    # то 'Финальная Цена' будет в колонке O, а 'БОНУС НАЧИСЛЕН (БОТОМ)?' в P.
    
    result = await gspread_retry_operation(ws.append_row, data_to_append)
    
    if result is not None:
        print(f"✅ Заказ пользователя {user_id} ({data.get('route_name')}) записан в G-Sheets.")
        return True
    else:
        print(f"❌ Не удалось записать заказ пользователя {user_id} после повторных попыток.")
        return False
        
# ------------------------------------
# ФУНКЦИИ ОБНОВЛЕНИЯ ДАННЫХ
# ------------------------------------

async def update_user_language_in_sheet(user_id: int, lang: str) -> bool:
    """
    Ищет пользователя по ID в листе 'Users' и обновляет столбец 'ЯЗЫК'.
    """
    ws = get_worksheet_by_name(SPREADSHEET_NAME, USERS_WORKSHEET_NAME)
    if ws is None:
        return False

    try:
        # 1. Получаем все данные для поиска
        data = await gspread_retry_operation(ws.get_all_values)
        
        if not data or len(data) < 2:
            print(f"⚠️ Не найдены данные в листе '{USERS_WORKSHEET_NAME}'.")
            return False
            
        header = data[0]
        rows = data[1:]
        
        # 2. Определяем столбцы
        header_norm = [h.strip().upper() for h in header] 
        
        try:
            # Используем Telegram ID для поиска
            id_col_idx = header_norm.index("TELEGRAM ID") 
            # Используем ЯЗЫК для обновления (предполагаем, что этот заголовок есть)
            lang_col_idx = header_norm.index("ЯЗЫК") 
        except ValueError:
            print("❌ Ошибка: Не найдены заголовки 'TELEGRAM ID' или 'ЯЗЫК' в листе Users. Проверьте имена колонок.")
            return False
            
        # 3. Ищем строку с нужным user_id
        target_row_number = None
        for row_index, row in enumerate(rows):
            # Проверка, что столбец существует и ID совпадает
            if id_col_idx < len(row) and row[id_col_idx] == str(user_id):
                target_row_number = row_index + 2 
                break
        
        if target_row_number is None:
            # Если пользователь не найден, это нормально, если он еще не зарегистрировался полностью.
            return True 
            
        # 4. Обновляем ячейку
        lang_col_gspread = lang_col_idx + 1 
        
        result = await gspread_retry_operation(
            ws.update_cell, target_row_number, lang_col_gspread, lang
        )
        
        if result is not None:
            return True
        else:
            print(f"❌ Не удалось обновить язык пользователя {user_id} после повторных попыток.")
            return False
            
    except Exception as e:
        print(f"❌ Непредвиденная ошибка при обновлении языка в G-Sheets: {e}")
        return False


# ------------------------------------
# ❗ ФУНКЦИЯ: ОБНОВЛЕНИЕ БОНУСНОГО БАЛАНСА 
# ------------------------------------

async def update_user_bonus_balance(user_id: int, new_balance: float) -> bool:
    """
    Ищет пользователя по ID в листе 'Users' и обновляет столбец 'БОНУСНЫЙ БАЛАНС (КГ)'.
    """
    ws = get_worksheet_by_name(SPREADSHEET_NAME, USERS_WORKSHEET_NAME)
    if ws is None:
        return False

    try:
        # 1. Получаем все данные для поиска строки пользователя
        data = await gspread_retry_operation(ws.get_all_values)
        
        if not data or len(data) < 2:
            print(f"⚠️ Не найдены данные в листе '{USERS_WORKSHEET_NAME}' для обновления баланса.")
            return False
            
        header = data[0]
        rows = data[1:]
        header_norm = [h.strip().upper() for h in header] 
        
        try:
            # Телеграм ID находится в колонке A (индекс 0)
            id_col_idx = header_norm.index("TELEGRAM ID") 
            # Бонусный баланс находится в колонке G (индекс 6)
            balance_col_idx = header_norm.index("БОНУСНЫЙ БАЛАНС (КГ)") 
        except ValueError:
            print("❌ Ошибка: Не найдены заголовки 'TELEGRAM ID' или 'БОНУСНЫЙ БАЛАНС (КГ)' в листе Users. Проверьте имена колонок.")
            return False
            
        # 2. Ищем строку с нужным user_id
        target_row_number = None
        for row_index, row in enumerate(rows):
            # Проверка, что ID столбец существует в строке
            if id_col_idx < len(row) and row[id_col_idx] == str(user_id):
                target_row_number = row_index + 2 # +1 заголовок, +1 потому что list index starts from 0
                break
        
        if target_row_number is None:
            print(f"⚠️ Пользователь с ID {user_id} не найден для обновления баланса.")
            return False
            
        # 3. Обновляем ячейку в колонке G
        balance_col_gspread = balance_col_idx + 1 # Gspread использует 1-based indexing
        
        # Форматируем баланс до двух знаков после запятой, используя точку (для G-Sheets)
        formatted_balance = "{:.2f}".format(new_balance).replace(',', '.')
        
        result = await gspread_retry_operation(
            ws.update_cell, target_row_number, balance_col_gspread, formatted_balance
        )
        
        if result is not None:
            # print(f"✅ Баланс пользователя {user_id} обновлен до {formatted_balance} кг в G-Sheets (строка {target_row_number}).") 
            return True
        else:
            print(f"❌ Не удалось обновить баланс пользователя {user_id} после повторных попыток.")
            return False
            
    except Exception as e:
        print(f"❌ Непредвиденная ошибка при обновлении баланса в G-Sheets: {e}")
        return False


# ------------------------------------
# ❗ ФУНКЦИИ ДЛЯ МОНИТОРИНГА БОНУСОВ (КОРРЕКТИРОВКА ИНДЕКСОВ)
# ------------------------------------

async def get_orders_to_credit() -> List[Dict[str, Any]]:
    """
    Получает список заказов, готовых к начислению бонуса (менеджер отметил 'ДА', бот еще не обработал).
    """
    ws = get_worksheet_by_name(SPREADSHEET_NAME, ORDERS_WORKSHEET_NAME)
    if ws is None:
        return []

    try:
        data = await gspread_retry_operation(ws.get_all_values)
        
        if not data or len(data) < 2:
            return []
            
        header = data[0]
        rows = data[1:]
        
        header_norm = [h.strip().upper() for h in header]
        
        # ⚠️ ИСПРАВЛЕННЫЕ ИНДЕКСЫ на основе ПРЕДПОЛАГАЕМОЙ новой структуры:
        try:
            id_col_idx = header_norm.index("TELEGRAM ID") 
            weight_col_idx = header_norm.index("ОБЩИЙ ВЕС (КГ)") # F (индекс 5) 
            inviter_col_idx = header_norm.index("РЕФЕРАЛ ID (INVITER)") # K (индекс 10)
            # Внимание: 'БОНУС НАЧИСЛЕН?' - это L (индекс 11) - триггер менеджера
            manager_trigger_col_idx = header_norm.index("БОНУС НАЧИСЛЕН?")
            # Внимание: 'БОНУС НАЧИСЛЕН (БОТОМ)?' - это P (индекс 15) - флаг бота
            bot_processed_col_idx = header_norm.index("БОНУС НАЧИСЛЕН (БОТОМ)?") 
        except ValueError as e:
            print(f"❌ Критическая ошибка: Не найден необходимый заголовок в Orders. Проверьте имена колонок: {e}.")
            return []

        orders_to_credit = []
        for row_index, row in enumerate(rows):
            
            max_idx = max(id_col_idx, weight_col_idx, inviter_col_idx, manager_trigger_col_idx, bot_processed_col_idx)
            if len(row) <= max_idx:
                # Если строка короче, чем максимальный индекс нужных колонок, пропускаем.
                # Это важно, так как мы добавили новые колонки M, N, O
                continue 

            manager_flag_value = row[manager_trigger_col_idx].strip().upper()
            bot_flag_value = row[bot_processed_col_idx].strip() 

            # Условие для обработки ботом: Менеджер 'ДА' и Бот '' (пусто)
            if manager_flag_value == "ДА" and bot_flag_value == '':
                try:
                    user_id = int(row[id_col_idx])
                    
                    # Получаем Общий Вес из колонки F
                    total_weight_str = row[weight_col_idx]
                    # Безопасное преобразование: замена запятых на точки и обработка пустой строки
                    total_weight = float(total_weight_str.replace(',', '.').strip() or 0.0) 
                    
                    # Получаем ID пригласившего из колонки K
                    inviter_id_str = row[inviter_col_idx].strip()
                    inviter_id = int(inviter_id_str) if inviter_id_str.isdigit() else None
                    
                    orders_to_credit.append({
                        "user_id": user_id,
                        "total_weight": total_weight, 
                        "inviter_id": inviter_id,
                        "row_number": row_index + 2 
                    })
                except (ValueError, TypeError) as e:
                    print(f"⚠️ Пропуск строки {row_index + 2}: Некорректные данные для ID/Веса/Inviter. {e}")
                    continue
        
        return orders_to_credit
    
    except Exception as e:
        print(f"❌ Непредвиденная ошибка при чтении заказов из G-Sheets: {e}")
        return []

async def mark_bonus_as_processed(row_number: int) -> bool:
    """
    Устанавливает флаг 'ДА' в колонке 'БОНУС НАЧИСЛЕН (БОТОМ)?' (P) для указанной строки.
    """
    ws = get_worksheet_by_name(SPREADSHEET_NAME, ORDERS_WORKSHEET_NAME)
    if ws is None:
        return False
        
    try:
        header = await gspread_retry_operation(ws.row_values, 1)
        if not header:
            return False
            
        header_norm = [h.strip().upper() for h in header]
        
        try:
            # Используем точное название 'БОНУС НАЧИСЛЕН (БОТОМ)?'
            bot_processed_col_idx = header_norm.index("БОНУС НАЧИСЛЕН (БОТОМ)?")
            col_to_update = bot_processed_col_idx + 1 
        except ValueError:
            print("❌ Ошибка: Не найден заголовок 'БОНУС НАЧИСЛЕН (БОТОМ)?' в листе Orders.")
            return False
            
        # Обновляем ячейку
        result = await gspread_retry_operation(
            ws.update_cell, row_number, col_to_update, "ДА" 
        )
        
        if result is not None:
            # print(f"✅ Статус бонуса для строки {row_number} успешно отмечен как 'ДА'.")
            return True
        else:
            print(f"❌ Не удалось отметить статус бонуса для строки {row_number} после повторных попыток.")
            return False
            
    except Exception as e:
        print(f"❌ Непредвиденная ошибка при обновлении статуса бонуса в G-Sheets: {e}")
        return False


# ------------------------------------
# 3. ФУНКЦИИ ЧТЕНИЯ ДАННЫХ
# ------------------------------------

async def get_user_data_from_sheet(user_id: int) -> Optional[Dict[str, Any]]:
    """
    Ищет пользователя по ID в листе 'Users' и возвращает его данные,
    включая бонусный баланс из колонки G.
    """
    ws = get_worksheet_by_name(SPREADSHEET_NAME, USERS_WORKSHEET_NAME)
    if ws is None:
        return None
    
    try:
        # Получаем все данные для надежности
        data = await gspread_retry_operation(ws.get_all_values)
        
        if not data or len(data) < 2:
            return None
            
        header = data[0]
        rows = data[1:]
        
        # ПОИСК ЗАГОЛОВКОВ
        header_norm = [h.strip().upper() for h in header] 
        
        try:
            id_col = header_norm.index("TELEGRAM ID") 
            name_col = header_norm.index("ИМЯ КЛИЕНТА") 
            phone_col = header_norm.index("ТЕЛЕФОН") 
            lang_col = header_norm.index("ЯЗЫК") 
            username_col = header_norm.index("USERNAME TG")
            # ❗ ЧТЕНИЕ БОНУСНОГО БАЛАНСА ИЗ КОЛОНКИ G
            balance_col = header_norm.index("БОНУСНЫЙ БАЛАНС (КГ)") 
            
        except ValueError as ve:
            print(f"❌ Ошибка: Не найдены заголовки столбцов в листе 'Users'. Ожидался заголовок 'БОНУСНЫЙ БАЛАНС (КГ)'.")
            return None

        for row in rows:
            # Убеждаемся, что ID-столбец существует в строке перед проверкой
            if id_col < len(row) and row[id_col] == str(user_id):
                
                def get_row_value(col_index, default=None):
                    # Проверяем на выход за границы и на пустую строку
                    val = row[col_index].strip() if col_index >= 0 and col_index < len(row) else None
                    return val if val else default

                # Получаем бонусный баланс как строку (users.py будет конвертировать в float)
                bonus_balance_str = get_row_value(balance_col, "0.0")
                
                return {
                    "username": get_row_value(username_col), 
                    "full_name": get_row_value(name_col),
                    "phone_number": get_row_value(phone_col),
                    # ❗ ПЕРЕДАЕМ БАЛАНС (как строку, users.py преобразует его в float)
                    "bonus_kilograms": bonus_balance_str, 
                    # Поле referrer_id не представлено в get_user_data_from_sheet
                    "referrer_id": None, 
                    "lang": get_row_value(lang_col, "ru")
                }
        
        return None 
    
    except Exception as e:
        print(f"❌ Непредвиденная ошибка при чтении данных пользователя из G-Sheets: {e}")
        return None


# ------------------------------------
# 🌟 НОВАЯ ФУНКЦИЯ: ПОЛУЧЕНИЕ ЗАКАЗОВ ПОЛЬЗОВАТЕЛЯ 🌟
# ------------------------------------

async def get_user_orders(user_id: int) -> List[Dict[str, Any]]:
    """
    Ищет все заказы пользователя по Telegram ID в листе 'Orders' и возвращает их, 
    используя указанные колонки.
    
    Колонки: A, D, E, F, G, I, J, O (Telegram ID, Направление, Объем, Вес, Дата, Статус, Трек-номер, Финальная цена)
    """
    ws = get_worksheet_by_name(SPREADSHEET_NAME, ORDERS_WORKSHEET_NAME)
    if ws is None:
        return []
    
    try:
        data = await gspread_retry_operation(ws.get_all_values)
        
        if not data or len(data) < 2:
            return []
            
        header = data[0]
        rows = data[1:]
        
        # 1. Определяем индексы колонок
        header_norm = [h.strip().upper() for h in header] 
        
        try:
            id_col = header_norm.index("TELEGRAM ID") # A (индекс 0)
            route_col = header_norm.index("НАПРАВЛЕНИЕ")  # D (индекс 3)
            volume_col = header_norm.index("ОБЪЕМ (М³)") # E (индекс 4)
            weight_col = header_norm.index("ОБЩИЙ ВЕС (КГ)") # F (индекс 5)
            date_col = header_norm.index("ДАТА ЗАКАЗА") # G (индекс 6)
            status_col = header_norm.index("ТЕКУЩИЙ СТАТУС") # I (индекс 8)
            track_col = header_norm.index("ТРЕК-НОМЕР") # J (индекс 9)
            # Финальная Цена (к оплате) - это O по вашей структуре
            final_price_col = header_norm.index("ФИНАЛЬНАЯ ЦЕНА") # O (индекс 14)

        except ValueError as ve:
            print(f"❌ Ошибка: Не найдены заголовки столбцов в листе 'Orders'. Проверьте заголовки! {ve}")
            return []

        user_orders = []
        for row in rows:
            # Проверяем, что ID-столбец существует в строке и ID совпадает
            if id_col < len(row) and row[id_col] == str(user_id):
                
                # Функция для безопасного извлечения значения
                def get_row_value(col_index, default=""):
                    # Проверяем, что колонка существует в текущей строке
                    if col_index < len(row):
                        return row[col_index].strip()
                    return default

                # J - Трек-номер: если пусто, то "в процессе"
                track_number = get_row_value(track_col)
                track_info = track_number if track_number else "в процессе"
                
                # O - Финальная Цена
                final_price_str = get_row_value(final_price_col)
                
                # Функция для безопасного преобразования в число и форматирования
                def format_price(price_str):
                    try:
                        # Замена запятой на точку и удаление лишних пробелов для float()
                        price = float(price_str.replace(',', '.').strip())
                        return f"{price:,.2f} USD".replace(",", " ")
                    except (ValueError, TypeError):
                        # Если преобразование не удалось, возвращаем исходную строку с USD (или пустую)
                        return f"{price_str} USD" if price_str else "N/A"
                        
                # Функция для безопасного преобразования веса/объема
                def format_numeric(value_str):
                    try:
                        # Замена запятой на точку и удаление лишних пробелов для float()
                        return str(float(value_str.replace(',', '.').strip()))
                    except (ValueError, TypeError):
                        return value_str
                
                user_orders.append({
                    "direction": get_row_value(route_col),
                    "volume": format_numeric(get_row_value(volume_col)) + " м³", # Добавляем единицы
                    "weight": format_numeric(get_row_value(weight_col)) + " кг", # Добавляем единицы
                    "date": get_row_value(date_col),
                    "status": get_row_value(status_col),
                    "track_info": track_info,
                    "price": format_price(final_price_str),
                })
        
        return user_orders
    
    except Exception as e:
        print(f"❌ Непредвиденная ошибка при чтении заказов пользователя из G-Sheets: {e}")
        return []