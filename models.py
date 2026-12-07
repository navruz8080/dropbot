from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base


# -----------------------------
# 1. Таблица ПОЛЬЗОВАТЕЛЕЙ
# -----------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=False)  # Telegram ID
    full_name = Column(String)
    phone_number = Column(String)
    lang = Column(String, default="ru")
    pvz = Column(String, nullable=True)
    cargo_category = Column(String, nullable=True)
    bonus_balance = Column(Float, default=0.0)
    referrer_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # связи
    referred_users = relationship("User", remote_side=[id])
    orders = relationship("Order", back_populates="user")
    packages = relationship("Package", back_populates="user")


# -----------------------------
# 2. Таблица ПВЗ
# -----------------------------
class PVZ(Base):
    __tablename__ = "pvz"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String)
    city = Column(String)


# -----------------------------
# 3. Склады (Иу, Худжанд, Душанбе...)
# -----------------------------
class Warehouse(Base):
    __tablename__ = "warehouses"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    city = Column(String)


# -----------------------------
# 4. ЗАКАЗЫ (груз >100 кг)
# -----------------------------
class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    route = Column(String)
    weight = Column(Float)
    volume = Column(Float)
    initial_price = Column(Float)
    final_price = Column(Float)
    track_number = Column(String, nullable=True)
    status = Column(String, default="В ожидании")
    created_at = Column(DateTime, default=datetime.utcnow)

    bonus_debited = Column(Float, default=0.0)

    user = relationship("User", back_populates="orders")


# -----------------------------
# 5. ПОСЫЛКИ до 100 кг (Packages)
# -----------------------------
class Package(Base):
    __tablename__ = "packages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    track_pdd = Column(String)    # трек-номер ПДД
    description = Column(Text)
    pvz = Column(String)
    status = Column(String, default="Ожидается на складе")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="packages")
