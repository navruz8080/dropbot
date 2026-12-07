from typing import Optional, Dict, Any
from sqlalchemy import select, update, insert, func, text
from database.db import async_session, Base
from sqlalchemy import BigInteger, String, Integer, Numeric, Column, TIMESTAMP, ForeignKey
from datetime import datetime
from services.telegram_safe import safe_send_message
from services.banned_users import is_phone_banned, is_user_banned

# !!! ИСПРАВЛЕНО: УДАЛЕН импорт users_service, чтобы избежать циклической зависимости
from services.orders import get_unprocessed_orders_from_db, mark_order_as_processed_in_db
# Если orders_service.py не существует, вам нужно создать этот файл и добавить в него заглушки!

# ================================
# ГЛОБАЛЬНЫЕ ХРАНИЛИЩА (Оставлены для совместимости, но не используются в функциях)
# ================================
user_lang: Dict[int, str] = {}
user_profiles_db: Dict[int, Dict[str, Any]] = {}

# ================================
# SQLAlchemy МОДЕЛИ
# ================================

class User(Base):
    __tablename__ = "users"

    user_id = Column(BigInteger, primary_key=True)
    full_name = Column(String(120))
    phone = Column(String(40))
    username = Column(String(120))
    language = Column(String(10), default="ru")
    pvz_id = Column(Integer, ForeignKey("pvz.id"))
    referral_id = Column(BigInteger)
    bonus_balance = Column(Numeric(10, 2), default=0)
    cargo_category = Column(String(120))
    user_code = Column(String(24), unique=True, nullable=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


class PVZ(Base):
    __tablename__ = "pvz"

    id = Column(Integer, primary_key=True)
    name = Column(String(200))
    address = Column(String(300))
    city = Column(String(100))
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


class Referral(Base):
    __tablename__ = "referrals"

    id = Column(Integer, primary_key=True)
    referrer_id = Column(BigInteger)
    invited_id = Column(BigInteger)
    order_id = Column(Integer)
    bonus_given = Column(Numeric(10, 2))
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


# ================================
# 1. Проверка регистрации
# ================================
async def is_user_registered(user_id: int) -> bool:
    async with async_session() as session:
        result = await session.execute(
            select(User.full_name, User.phone, User.pvz_id).where(User.user_id == user_id)
        )
        row = result.first()
        if not row:
            return False
        return bool(row[0] and row[1] and row[2])


# ================================
# 2. Профиль пользователя
# ================================
async def get_user_profile(user_id: int) -> Optional[dict]:
    """Получает все данные профиля из БД."""
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.user_id == user_id)
        )
        user = result.scalar()

        if not user:
            return None

        # Возвращаем профиль напрямую, БЕЗ ЗАПИСИ В user_profiles_db
        return {
            "user_id": user.user_id,
            "full_name": user.full_name,
            "phone_number": user.phone,
            "username": user.username,
            "language": user.language,
            "pvz_id": user.pvz_id,
            "referral_id": user.referral_id,
            "cargo_category": user.cargo_category,
            "bonus_balance": float(user.bonus_balance or 0),
            "user_code": getattr(user, "user_code", None),
        }


# ================================
# ⭐ Совместимость со старым кодом
# ================================
async def get_user_info(user_id: int) -> Optional[dict]:
    return await get_user_profile(user_id)


# ================================
# 3. Создать / обновить пользователя
# ================================
async def get_or_create_user(user_id: int, username: Optional[str]) -> None:
    """Создает пользователя, если его нет, или обновляет его username."""
    if await is_user_banned(user_id):
        return
    async with async_session() as session:
        result = await session.execute(select(User.user_id).where(User.user_id == user_id))
        exists = result.scalar()

        if exists:
            await session.execute(
                update(User)
                .where(User.user_id == user_id)
                .values(username=username)
            )
        else:
            await session.execute(
                insert(User).values(
                    user_id=user_id,
                    username=username,
                    language="ru",
                    bonus_balance=0
                )
            )

        await session.commit()

    # ❌ Удален вызов: await get_user_profile(user_id)


# ================================
# 4. Завершение регистрации
# ================================
async def create_user_profile(
    user_id: int,
    full_name: str,
    phone_number: str,
    lang: str,
    pvz: int,
    cargo_category: str
):
    """Создание или обновление профиля пользователя после регистрации."""
    if await is_user_banned(user_id) or await is_phone_banned(phone_number):
        return False
    async with async_session() as session:

        result = await session.execute(
            select(User).where(User.user_id == user_id)
        )
        user = result.scalar_one_or_none()

        if user:
            # Обновление существующего
            await session.execute(
                update(User)
                .where(User.user_id == user_id)
                .values(
                    full_name=full_name,
                    phone=phone_number,
                    language=lang,
                    pvz_id=pvz,
                    cargo_category=cargo_category
                )
            )
        else:
            # Создание нового
            new_user = User(
                user_id=user_id,
                full_name=full_name,
                phone=phone_number,
                language=lang,
                pvz_id=pvz,
                cargo_category=cargo_category
            )
            session.add(new_user)

        await session.commit()

    return True


# Функция изменения категории груза пользователя
async def update_user_category(user_id: int, cargo_category: str) -> None:
    """
    Обновление категории груза пользователя (только в БД).
    """
    async with async_session() as session:
        await session.execute(
            update(User)
            .where(User.user_id == user_id)
            .values(cargo_category=cargo_category)
        )
        await session.commit()


# ================================
# 5. Получить язык пользователя
# ================================
async def get_user_language(user_id: int) -> str:
    """Получает язык пользователя из БД. Если пользователя нет, возвращает 'ru'."""
    async with async_session() as session:
        result = await session.execute(
            select(User.language).where(User.user_id == user_id)
        )
        lang = result.scalar()
        if lang:
            # Обновляем кэш для совместимости
            user_lang[user_id] = lang
            return lang
        # Если пользователя нет, возвращаем язык по умолчанию
        user_lang[user_id] = "ru"
        return "ru"


# ================================
# 6. Установить язык
# ================================
async def set_user_language(user_id: int, lang: str) -> None:
    """Обновляет язык пользователя в БД и в кэше."""
    async with async_session() as session:
        await session.execute(
            update(User)
            .where(User.user_id == user_id)
            .values(language=lang)
        )
        await session.commit()
    
    # Обновляем кэш для совместимости
    user_lang[user_id] = lang


# ================================
# 6. ПВЗ
# ================================
async def get_user_pvz(user_id: int) -> Optional[int]:
    """Получает ID пункта выдачи (ПВЗ) пользователя из БД."""
    async with async_session() as session:
        result = await session.execute(select(User.pvz_id).where(User.user_id == user_id))
        return result.scalar()

# 🟢 НОВАЯ ФУНКЦИЯ: Обновление/сброс ПВЗ
async def update_user_pvz(user_id: int, pvz_id: Optional[int]) -> None:
    """Устанавливает или сбрасывает (если pvz_id=None) ID пункта выдачи пользователя."""
    async with async_session() as session:
        await session.execute(
            update(User)
            .where(User.user_id == user_id)
            .values(pvz_id=pvz_id)
        )
        await session.commit()

# ================================
# 7. Рефералы
# ================================
async def set_referrer_id(user_id: int, referrer_id: int) -> None:
    """Сохраняет ID пользователя, пригласившего текущего пользователя (если не задан)."""
    async with async_session() as session:
        await session.execute(
            update(User)
            .where(User.user_id == user_id)
            .where(User.referral_id.is_(None))
            .values(referral_id=referrer_id)
        )
        await session.commit()


async def get_referrer_id(user_id: int) -> Optional[int]:
    """Получает ID пригласившего пользователя из БД."""
    async with async_session() as session:
        result = await session.execute(select(User.referral_id).where(User.user_id == user_id))
        return result.scalar()


# ================================
# 8. Получить список рефералов с бонусами
# ================================
async def get_user_referrals(user_id: int) -> list[dict]:
    """
    Список приглашённых с кг и числом выдач.

    Источник — выданные посылки (5% веса), а не таблица referrals:
    баланс начислялся с выдач, а строки в referrals писались не всегда.
    """
    async with async_session() as session:
        result = await session.execute(
            text(
                """
                SELECT
                    u.user_id AS invited_id,
                    u.full_name,
                    u.username,
                    u.created_at AS joined_at,
                    u.avatar,
                    COALESCE(u.face_id, MOD(ABS(u.user_id), 48)) AS face_id,
                    COALESCE(SUM(
                        CASE
                            WHEN UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                                 AND COALESCE(p.weight, 0) > 0
                            THEN ROUND((p.weight * 0.05)::numeric, 2)
                            ELSE 0
                        END
                    ), 0) AS total_bonus,
                    COUNT(p.id) FILTER (
                        WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                    ) AS count_orders
                FROM users u
                LEFT JOIN packages p ON p.user_id = u.user_id
                WHERE u.referral_id = :uid
                GROUP BY u.user_id
                ORDER BY total_bonus DESC, count_orders DESC, u.created_at DESC
                """
            ),
            {"uid": user_id},
        )
        rows = result.fetchall()

        referrals = []
        for row in rows:
            referrals.append({
                "invited_id": int(row.invited_id),
                "full_name": row.full_name or f"ID: {row.invited_id}",
                "username": row.username,
                "joined_at": row.joined_at,
                "avatar": row.avatar,
                "face_id": int(row.face_id or 0),
                "total_bonus": float(row.total_bonus or 0),
                "count_orders": int(row.count_orders or 0),
            })
        return referrals


# ================================
# 8. Бонусы
# ================================
async def get_bonus_kilograms(user_id: int) -> float:
    """Получает текущий бонусный баланс пользователя из БД."""
    async with async_session() as session:
        result = await session.execute(
            select(User.bonus_balance).where(User.user_id == user_id)
        )
        return float(result.scalar() or 0)


async def add_bonus_kilograms(user_id: int, kg: float) -> None:
    """Добавляет бонусы: лот со сроком жизни + баланс."""
    from services.bonus_lots import add_bonus_kilograms as credit_lots

    await credit_lots(user_id, kg, source="referral")


async def calculate_max_debit_limit(total_weight: float) -> float:
    """Рассчитывает максимальный лимит списания (20% веса, но не более 100 кг)."""
    if total_weight <= 0:
        return 0.0
    return round(min(total_weight * 0.20, 100), 2)


async def debit_bonus_kilograms(user_id: int, kg: float, total_weight: float) -> float:
    """Списывает бонусы с учетом лимита (FIFO по лотам)."""
    from services.bonus_lots import debit_bonus_kilograms_plain

    current = await get_bonus_kilograms(user_id)
    max_allowed = await calculate_max_debit_limit(total_weight)
    to_debit = min(kg, current, max_allowed)
    if to_debit <= 0:
        return 0.0
    return await debit_bonus_kilograms_plain(user_id, to_debit)


# ================================
# 9. Бонусы БД (Новая реализация)
# ================================
async def process_bonus_payments(bot, translations):
    """
    Обрабатывает начисление бонусов по заказам из базы данных.
    Логика: Заказы, у которых есть inviter_id и total_weight >= 100, 
    начисляется бонус на bonus_balance пригласившего.
    """
    print("⏳ Запуск проверки бонусов (через БД)...")

    # 1. Получаем список необработанных заказов из БД
    orders = await get_unprocessed_orders_from_db() 
    
    if not orders:
        print("Нет необработанных бонусов.")
        return

    for order in orders:
        # ПРОВЕРКА: предполагается, что объект 'order' имеет атрибуты .id, .inviter_id, .total_weight
        try:
            order_id = order.id           
            inviter_id = order.referral_id # Используем referral_id из User, если это поле в заказе
            total_weight = order.total_weight 

            # Проверяем условия начисления бонуса
            bonus = 0.0
            if inviter_id and total_weight >= 100:
                bonus = min(total_weight * 0.05, 100.0)

            if bonus > 0:
                # 2. Начисление бонуса в таблицу users
                # ИСПОЛЬЗУЕМ ЛОКАЛЬНУЮ ФУНКЦИЮ add_bonus_kilograms
                await add_bonus_kilograms(inviter_id, bonus)

                # Отправка уведомления пользователю с учетом языка из БД
                lang = await get_user_language(inviter_id)
                
                # Используем total_weight для параметра weight в сообщении
                msg = translations["messages"][lang]["notifications"]["bonus_credited"].format(
                    bonus=bonus,
                    weight=total_weight
                )
                await safe_send_message(bot=bot, chat_id=inviter_id, text=msg)

            # 3. Отметка заказа как обработанного (даже если бонус 0, чтобы не обрабатывать повторно)
            await mark_order_as_processed_in_db(order_id)
            
        except Exception as e:
            # Логируем ошибку, но продолжаем обработку других заказов
            print(f"❌ Ошибка обработки бонуса для заказа ID {order.id}: {e}")
            
    print("Готово.")


# ================================
# 10. История начисленных бонусов
# ================================
async def get_bonus_history(user_id: int, limit: int = 20) -> list[dict]:
    """
    Возвращает историю начисленных бонусов для пользователя (как реферера).
    Данные берутся из таблицы referrals + orders.
    """
    async with async_session() as session:
        query = text(
            """
            SELECT
                r.id,
                r.bonus_given,
                r.created_at,
                o.route,
                o.total_weight,
                o.id AS order_id,
                u.full_name AS invited_name
            FROM referrals r
            LEFT JOIN orders o ON o.id = r.order_id
            LEFT JOIN users u ON u.user_id = r.invited_id
            WHERE r.referrer_id = :uid
            ORDER BY r.created_at DESC
            LIMIT :lim
            """
        )
        rows = (await session.execute(query, {"uid": user_id, "lim": limit})).fetchall()

    history = []
    for row in rows:
        history.append(
            {
                "id": row.id,
                "bonus": float(row.bonus_given or 0),
                "created_at": row.created_at,
                "route": row.route or "",
                "total_weight": float(row.total_weight or 0) if hasattr(row, "total_weight") else 0.0,
                "order_id": row.order_id,
                "invited_name": row.invited_name or "",
            }
        )
    return history

# ================================
# 10. Обновление профиля (НОВЫЕ ФУНКЦИИ)
# ================================
async def update_user_phone(user_id: int, new_phone_number: str) -> None:
    """
    Обновляет номер телефона пользователя в БД.
    """
    async with async_session() as session:
        await session.execute(
            update(User)
            .where(User.user_id == user_id)
            .values(phone=new_phone_number)
        )
        await session.commit()

async def update_user_full_name(user_id: int, new_full_name: str) -> None:
    """
    Обновляет ФИО пользователя в БД.
    """
    async with async_session() as session:
        await session.execute(
            update(User)
            .where(User.user_id == user_id)
            .values(full_name=new_full_name)
        )
        await session.commit()

# Функция изменения категории груза пользователя (Перемещена для логической группировки, но остается неизменной)
async def update_user_category(user_id: int, cargo_category: str) -> None:
    """
    Обновление категории груза пользователя (только в БД).
    """
    async with async_session() as session:
        await session.execute(
            update(User)
            .where(User.user_id == user_id)
            .values(cargo_category=cargo_category)
        )
        await session.commit()

async def get_user_cargo_category(user_id: int) -> Optional[str]:
    """Получает текущую категорию груза пользователя из БД."""
    async with async_session() as session:
        result = await session.execute(
            select(User.cargo_category)
            .where(User.user_id == user_id)
        )
        return result.scalar_one_or_none()