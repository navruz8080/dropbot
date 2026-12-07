# database/models.py (УНИФИЦИРОВАННЫЙ ФАЙЛ ДЛЯ ОБОИХ БОТОВ)

from sqlalchemy.orm import declarative_base
from sqlalchemy import (
    Column,
    Integer,
    BigInteger,
    String,
    Numeric,
    TIMESTAMP,
    ForeignKey,
    Text,
    Boolean,
)
from datetime import datetime

Base = declarative_base()

# ---------------------------------------------------------
# USERS (Совпадает с вашей версией)
# ---------------------------------------------------------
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
    user_code = Column(String(24), unique=True, nullable=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)


# ---------------------------------------------------------
# PVZ (Пункт Выдачи Заказов)
# Мы используем PVZ, чтобы избежать путаницы с pvz_points.
# ---------------------------------------------------------
class PVZ(Base):
    __tablename__ = "pvz" 
    # ВАЖНО: Если ваша таблица называется 'pvz_points', то используйте __tablename__ = "pvz_points"

    id = Column(Integer, primary_key=True)
    name = Column(String(200))
    address = Column(String(300))
    city = Column(String(100))
    # Если в таблице pvz_points есть колонка 'code', добавьте ее:
    # code = Column(String(20), unique=True, nullable=False)


# ---------------------------------------------------------
# WORKERS (Работник склада/ПВЗ)
# 🟢 ВЗЯТО ИЗ ВЕРСИИ БОТА РАБОТНИКА, ПЕРЕВЕДЕНО НА ORM
# ---------------------------------------------------------
class Worker(Base):
    __tablename__ = 'workers'

    id = Column('worker_id', BigInteger, primary_key=True) # 🟢 Имя колонки из скриншота
    telegram_id = Column(BigInteger, unique=True, nullable=True)
    login = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)
    # 🟢 Убедитесь, что PVZ-таблица называется "pvz" или "pvz_points"
    pvz_id = Column(Integer, ForeignKey('pvz.id'), nullable=True) 
    requires_password_change = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)


# ---------------------------------------------------------
# PACKAGES – посылки
# ---------------------------------------------------------
class Package(Base):
    __tablename__ = "packages"

    id = Column(Integer, primary_key=True)
    track_number = Column(String(120), unique=True)
    user_id = Column(BigInteger, ForeignKey("users.user_id"))
    description = Column(Text)
    pvz_id = Column(Integer, ForeignKey("pvz.id"))
    status = Column(String(100), default="Ожидается на складе ИУ")
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow)
    
    # ⚠️ КОЛОНКИ ИЗ СТАРЫХ CORE-МОДЕЛЕЙ, КОТОРЫХ НЕТ ЗДЕСЬ, НО МОГУТ БЫТЬ НУЖНЫ:
    # ❌ Если вам нужны колонки destination_pvz_id и current_location, добавьте их сюда:
    # destination_pvz_id = Column(Integer, ForeignKey("pvz.id"), nullable=True) 
    # current_location = Column(String(50))


# ---------------------------------------------------------
# PACKAGE HISTORY – история статусов
# ---------------------------------------------------------
class PackageHistory(Base):
    __tablename__ = "package_history"

    id = Column(Integer, primary_key=True)
    package_id = Column(Integer, ForeignKey("packages.id"))
    status = Column(String(120))
    timestamp = Column(TIMESTAMP, default=datetime.utcnow)


# ---------------------------------------------------------
# REVIEWS – отзывы клиентов
# ---------------------------------------------------------
class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.user_id"))
    package_id = Column(Integer, ForeignKey("packages.id"))
    rating = Column(Integer)
    comment = Column(Text)
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    is_published = Column(Boolean, default=True)