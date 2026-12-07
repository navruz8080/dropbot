from typing import Dict, Any, Optional, List
from database.db import async_session, Base
from sqlalchemy import Column, BigInteger, String, Integer, Numeric, TIMESTAMP, ForeignKey, Boolean
from datetime import datetime
from sqlalchemy import insert, select, update, text
from services.translations import translations 

# ================================
# SQLAlchemy МОДЕЛЬ ЗАКАЗА
# ================================
# ПРЕДПОЛАГАЕТСЯ, что у вас есть таблица orders, 
# которая должна содержать ID пригласившего (inviter_id)
# и статус обработки бонуса (bonus_processed).

class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.user_id"), nullable=False)
    # Поля, которые используются для расчета бонусов:
    inviter_id = Column(BigInteger, ForeignKey("users.user_id"), nullable=True) # ID пригласившего, нужен для бонуса
    total_weight = Column(Numeric(10, 2), default=0.0)
    bonus_processed = Column(Boolean, default=False) # Флаг, который проверяет фоновый цикл

    # Дополнительные поля заказа (пример)
    track_number = Column(String(100), unique=True)
    status = Column(String(50), default="new")
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    # ...


# ================================
# 1. Сохранение нового заказа (CRUD)
# ================================
async def save_new_order_to_db(user_id: int, order_data: Dict[str, Any], inviter_id: Optional[int] = None) -> bool:
    """
    Сохраняет данные заказа в базу данных SQL.
    Структура таблицы orders (из schema.sql): id, user_id, route, total_volume, total_weight, price, created_at
    """
    try:
        async with async_session() as session:
            # Используем прямой SQL запрос, так как структура БД соответствует schema.sql
            # Таблица orders имеет: id, user_id, route, total_volume, total_weight, price, created_at
            query = text("""
                INSERT INTO orders (user_id, route, total_volume, total_weight, price, created_at)
                VALUES (:user_id, :route, :total_volume, :total_weight, :price, NOW())
            """)
            
            await session.execute(query, {
                "user_id": user_id,
                "route": order_data.get("route", ""),
                "total_volume": order_data.get("total_volume", 0),
                "total_weight": order_data.get("total_weight", 0),
                "price": order_data.get("price", 0)
            })
            await session.commit()
            
            print(f"✅ Order DB Save: Новый заказ от пользователя {user_id} принят.")
            return True
    
    except Exception as e:
        print(f"❌ Order DB Save: Ошибка при сохранении заказа: {e}")
        import traceback
        traceback.print_exc()
        return False


# ================================
# 2. Основная функция (для вызова из хендлера)
# ================================
async def save_new_order_data(user_id: int, order_data: Dict[str, Any]):
    """
    Основная функция для сохранения данных заказа в базу данных.
    Получает ID пригласившего из users_service для записи в заказ.
    """
    # Импортируем только то, что нужно
    # Это может вызвать циклическую зависимость, но мы оставляем для вашей структуры:
    from services.users_service import get_referrer_id 

    # 1. Получаем ID пригласившего (referral_id)
    inviter_id = await get_referrer_id(user_id) 

    # 2. Сохранение в базу данных
    db_success = await save_new_order_to_db(user_id, order_data, inviter_id)
    
    if not db_success:
        print(f"❌ Order processing failed: DB save failed for user {user_id}")
        return
    # Логика начисления реферального бонуса выполняется в фоновом цикле


# ================================
# 3. ФУНКЦИИ ДЛЯ ЦИКЛА БОНУСОВ (Устраняют ImportError)
# ================================
# Эти функции необходимы для импорта в services/users.py (process_bonus_payments)

async def get_unprocessed_orders_from_db() -> List[Order]:
    """
    Получает список необработанных заказов для начисления бонусов.
    Критерии: bonus_processed = False И inviter_id не пустой.
    """
    async with async_session() as session:
        result = await session.execute(
            select(Order)
            .where(Order.bonus_processed == False)
            .where(Order.inviter_id.is_not(None))
        )
        # Возвращаем список объектов Order
        return result.scalars().all()


async def mark_order_as_processed_in_db(order_id: int) -> None:
    """
    Отмечает заказ как обработанный в плане начисления бонусов (bonus_processed = True).
    """
    async with async_session() as session:
        await session.execute(
            update(Order)
            .where(Order.id == order_id)
            .values(bonus_processed=True)
        )
        await session.commit()


# ================================
# 4. ПОЛУЧЕНИЕ ЗАКАЗОВ ПОЛЬЗОВАТЕЛЯ ИЗ SQL БД
# ================================
async def get_user_orders(user_id: int) -> List[Dict[str, Any]]:
    """
    Получает список заказов пользователя из базы данных SQL.
    Возвращает список словарей с данными заказов в формате, совместимом с предыдущей версией.
    Использует прямые SQL запросы, так как структура БД соответствует schema.sql.
    """
    try:
        async with async_session() as session:
            # Используем прямой SQL запрос, так как структура БД соответствует schema.sql
            # Таблица orders имеет: id, user_id, route, total_volume, total_weight, price, created_at
            query = text("""
                SELECT 
                    route as direction,
                    COALESCE(total_weight::text, '0') as weight,
                    COALESCE(total_volume::text, '0') as volume,
                    TO_CHAR(created_at, 'YYYY-MM-DD HH24:MI:SS') as date,
                    'В обработке' as status,
                    '' as track_info,
                    COALESCE(price::text, '0.00') || ' USD' as price
                FROM orders
                WHERE user_id = :user_id
                ORDER BY created_at DESC
                LIMIT 10
            """)
            
            result = await session.execute(query, {"user_id": user_id})
            rows = result.fetchall()
            
            orders_list = []
            for row in rows:
                orders_list.append({
                    "direction": row.direction or "-",
                    "weight": row.weight or "0",
                    "volume": row.volume or "0",
                    "date": row.date or "-",
                    "status": row.status or translations["in_processing"].get("ru", "В обработке"),
                    "track_info": row.track_info or translations["in_processing"].get("ru", "В обработке"),
                    "price": row.price or "0.00 USD"
                })
            
            return orders_list
                
    except Exception as e:
        print(f"❌ Error getting user orders from DB: {e}")
        import traceback
        traceback.print_exc()
        return []