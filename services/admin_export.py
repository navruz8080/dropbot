"""
Сервис для экспорта данных в Excel для админ-панели
"""
import os
from datetime import datetime
from typing import List, Dict, Any
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text
from database.db import async_session
from services.user_code import backfill_missing_user_codes
from services.admin_reports import ISSUED_REF_BONUS_SQL


# Цвета для заголовков
HEADER_FILL = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=12)
CELL_ALIGNMENT = Alignment(horizontal="left", vertical="center")


async def export_users_to_excel() -> str:
    """Экспортирует всех пользователей в Excel файл."""
    await backfill_missing_user_codes()
    async with async_session() as session:
        query = text("""
            SELECT 
                u.user_id,
                u.full_name,
                u.phone,
                u.username,
                u.user_code,
                p.name AS pvz_name,
                u.language,
                u.bonus_balance,
                u.cargo_category,
                u.created_at
            FROM users u
            LEFT JOIN pvz p ON p.id = u.pvz_id
            ORDER BY u.created_at DESC
        """)
        
        result = await session.execute(query)
        users = result.fetchall()
    
    # Создаем Excel файл
    wb = Workbook()
    ws = wb.active
    ws.title = "Пользователи"
    
    # Заголовки
    headers = [
        "ID",
        "ФИО",
        "Телефон",
        "Username",
        "Уникальный код",
        "ПВЗ",
        "Язык",
        "Бонусный баланс (кг)",
        "Категория груза",
        "Дата регистрации",
    ]
    
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = header
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CELL_ALIGNMENT
    
    # Данные
    for row_num, user in enumerate(users, 2):
        ws.cell(row=row_num, column=1, value=user[0])  # user_id
        ws.cell(row=row_num, column=2, value=user[1] or "")  # full_name
        ws.cell(row=row_num, column=3, value=user[2] or "")  # phone
        ws.cell(row=row_num, column=4, value=user[3] or "")  # username
        ws.cell(row=row_num, column=5, value=user[4] or "")  # user_code
        ws.cell(row=row_num, column=6, value=user[5] or "")  # pvz_name
        ws.cell(row=row_num, column=7, value=user[6] or "ru")  # language
        ws.cell(row=row_num, column=8, value=float(user[7] or 0))  # bonus_balance
        ws.cell(row=row_num, column=9, value=user[8] or "")  # cargo_category
        ws.cell(row=row_num, column=10, value=user[9].strftime('%Y-%m-%d %H:%M:%S') if user[9] else "")  # created_at

    # Ширина колонок (код может быть длиннее)
    widths = [14, 28, 16, 18, 22, 32, 8, 18, 16, 20]
    for col_num, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col_num)].width = w
    
    # Сохраняем файл
    filename = f"users_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    filepath = os.path.join("exports", filename)
    os.makedirs("exports", exist_ok=True)
    wb.save(filepath)
    
    return filepath


async def export_orders_to_excel() -> str:
    """Экспортирует все заказы в Excel файл."""
    async with async_session() as session:
        query = text("""
            SELECT 
                o.id,
                o.user_id,
                u.full_name,
                u.phone,
                o.route,
                o.total_volume,
                o.total_weight,
                o.price,
                o.created_at
            FROM orders o
            LEFT JOIN users u ON o.user_id = u.user_id
            ORDER BY o.created_at DESC
        """)
        
        result = await session.execute(query)
        orders = result.fetchall()
    
    # Создаем Excel файл
    wb = Workbook()
    ws = wb.active
    ws.title = "Заказы"
    
    # Заголовки
    headers = [
        "ID заказа", "ID пользователя", "ФИО", "Телефон",
        "Маршрут", "Объем (м³)", "Вес (кг)", "Цена (USD)", "Дата создания"
    ]
    
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = header
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CELL_ALIGNMENT
    
    # Данные
    for row_num, order in enumerate(orders, 2):
        ws.cell(row=row_num, column=1, value=order[0])  # id
        ws.cell(row=row_num, column=2, value=order[1])  # user_id
        ws.cell(row=row_num, column=3, value=order[2] or "")  # full_name
        ws.cell(row=row_num, column=4, value=order[3] or "")  # phone
        ws.cell(row=row_num, column=5, value=order[4] or "")  # route
        ws.cell(row=row_num, column=6, value=float(order[5] or 0))  # total_volume
        ws.cell(row=row_num, column=7, value=float(order[6] or 0))  # total_weight
        ws.cell(row=row_num, column=8, value=float(order[7] or 0))  # price
        ws.cell(row=row_num, column=9, value=order[8].strftime('%Y-%m-%d %H:%M:%S') if order[8] else "")  # created_at
    
    # Автоматическая ширина колонок
    for col_num in range(1, len(headers) + 1):
        column_letter = get_column_letter(col_num)
        ws.column_dimensions[column_letter].width = 20
    
    # Сохраняем файл
    filename = f"orders_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    filepath = os.path.join("exports", filename)
    os.makedirs("exports", exist_ok=True)
    wb.save(filepath)
    
    return filepath


async def export_packages_to_excel() -> str:
    """Экспортирует все посылки (packages) в Excel файл."""
    async with async_session() as session:
        query = text("""
            SELECT 
                p.id,
                p.track_number,
                p.user_id,
                u.full_name,
                u.phone,
                p.description,
                pvz.name as pvz_name,
                p.status,
                p.created_at,
                p.updated_at
            FROM packages p
            LEFT JOIN users u ON p.user_id = u.user_id
            LEFT JOIN pvz ON p.pvz_id = pvz.id
            ORDER BY p.created_at DESC
        """)
        
        result = await session.execute(query)
        packages = result.fetchall()
    
    # Создаем Excel файл
    wb = Workbook()
    ws = wb.active
    ws.title = "Посылки"
    
    # Заголовки
    headers = [
        "ID", "Трек-номер", "ID пользователя", "ФИО", "Телефон",
        "Описание", "ПВЗ", "Статус", "Дата создания", "Дата обновления"
    ]
    
    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = header
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CELL_ALIGNMENT
    
    # Данные
    for row_num, package in enumerate(packages, 2):
        ws.cell(row=row_num, column=1, value=package[0])  # id
        ws.cell(row=row_num, column=2, value=package[1] or "")  # track_number
        ws.cell(row=row_num, column=3, value=package[2])  # user_id
        ws.cell(row=row_num, column=4, value=package[3] or "")  # full_name
        ws.cell(row=row_num, column=5, value=package[4] or "")  # phone
        ws.cell(row=row_num, column=6, value=package[5] or "")  # description
        ws.cell(row=row_num, column=7, value=package[6] or "")  # pvz_name
        ws.cell(row=row_num, column=8, value=package[7] or "")  # status
        ws.cell(row=row_num, column=9, value=package[8].strftime('%Y-%m-%d %H:%M:%S') if package[8] else "")  # created_at
        ws.cell(row=row_num, column=10, value=package[9].strftime('%Y-%m-%d %H:%M:%S') if package[9] else "")  # updated_at
    
    # Автоматическая ширина колонок
    for col_num in range(1, len(headers) + 1):
        column_letter = get_column_letter(col_num)
        ws.column_dimensions[column_letter].width = 20
    
    # Сохраняем файл
    filename = f"packages_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    filepath = os.path.join("exports", filename)
    os.makedirs("exports", exist_ok=True)
    wb.save(filepath)
    
    return filepath


async def export_referrals_to_excel() -> str:
    """Экспорт рефералов: бонус = 5% веса выданных посылок приглашённого (как в Mini App)."""
    await backfill_missing_user_codes()
    async with async_session() as session:
        query = text(f"""
            SELECT
                u_ref.user_id as referrer_id,
                u_ref.user_code as referrer_code,
                u_ref.full_name as referrer_name,
                u_ref.phone as referrer_phone,
                u_inv.user_id as invited_id,
                u_inv.user_code as invited_code,
                u_inv.full_name as invited_name,
                u_inv.phone as invited_phone,
                COUNT(p.id) FILTER (
                    WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                ) as issued_count,
                COALESCE(SUM({ISSUED_REF_BONUS_SQL}), 0) as total_bonus,
                MAX(p.updated_at) FILTER (
                    WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                ) as last_issued_date,
                u_inv.created_at as invited_registered_at
            FROM users u_inv
            JOIN users u_ref ON u_inv.referral_id = u_ref.user_id
            LEFT JOIN packages p ON p.user_id = u_inv.user_id
            GROUP BY
                u_ref.user_id, u_ref.user_code, u_ref.full_name, u_ref.phone,
                u_inv.user_id, u_inv.user_code, u_inv.full_name, u_inv.phone, u_inv.created_at
            ORDER BY last_issued_date DESC NULLS LAST, invited_registered_at DESC
        """)

        result = await session.execute(query)
        referrals = result.fetchall()

    wb = Workbook()
    ws = wb.active
    ws.title = "Рефералы"

    headers = [
        "ID пригласившего",
        "Код пригласившего",
        "ФИО пригласившего",
        "Телефон пригласившего",
        "ID приглашенного",
        "Код приглашенного",
        "ФИО приглашенного",
        "Телефон приглашенного",
        "Выдано посылок",
        "Бонус 5% (кг)",
        "Последняя выдача",
        "Дата регистрации приглашенного",
    ]

    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = header
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CELL_ALIGNMENT

    for row_num, ref in enumerate(referrals, 2):
        ws.cell(row=row_num, column=1, value=ref[0])
        ws.cell(row=row_num, column=2, value=ref[1] or "")
        ws.cell(row=row_num, column=3, value=ref[2] or "")
        ws.cell(row=row_num, column=4, value=ref[3] or "")
        ws.cell(row=row_num, column=5, value=ref[4])
        ws.cell(row=row_num, column=6, value=ref[5] or "")
        ws.cell(row=row_num, column=7, value=ref[6] or "")
        ws.cell(row=row_num, column=8, value=ref[7] or "")
        ws.cell(row=row_num, column=9, value=int(ref[8] or 0))
        ws.cell(row=row_num, column=10, value=float(ref[9] or 0))
        ws.cell(row=row_num, column=11, value=ref[10].strftime('%Y-%m-%d %H:%M:%S') if ref[10] else "")
        ws.cell(row=row_num, column=12, value=ref[11].strftime('%Y-%m-%d %H:%M:%S') if ref[11] else "")

    widths = [16, 18, 28, 16, 16, 18, 28, 16, 16, 14, 20, 24]
    for col_num, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col_num)].width = w

    filename = f"referrals_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    filepath = os.path.join("exports", filename)
    os.makedirs("exports", exist_ok=True)
    wb.save(filepath)

    return filepath

