from sqlalchemy import Column, Integer, String, BigInteger, ForeignKey, Text, Numeric, TIMESTAMP
from sqlalchemy.orm import relationship
from database.database import Base
from datetime import datetime


class Package(Base):
    __tablename__ = "packages"

    id = Column(Integer, primary_key=True)
    track_number = Column(String(120), unique=True, nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.user_id"))
    description = Column(Text)
    pvz_id = Column(Integer, ForeignKey("pvz.id"))
    status = Column(String(120), default="Ожидается на складе ИУ")
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow)

    history = relationship("PackageHistory", back_populates="package")


class PackageHistory(Base):
    __tablename__ = "package_history"

    id = Column(Integer, primary_key=True)
    package_id = Column(Integer, ForeignKey("packages.id"))
    status = Column(String(120))
    timestamp = Column(TIMESTAMP, default=datetime.utcnow)

    package = relationship("Package", back_populates="history")
