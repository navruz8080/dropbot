from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from database import async_session
from models import User, Package, Order


# -------------------------------
# Создание нового пользователя
# -------------------------------
async def create_user(user_id, full_name, phone, lang, pvz, category, referrer=None):
    async with async_session() as session:
        try:
            new_user = User(
                id=user_id,
                full_name=full_name,
                phone_number=phone,
                lang=lang,
                pvz=pvz,
                cargo_category=category,
                referrer_id=referrer
            )
            session.add(new_user)
            await session.commit()
            return True

        except SQLAlchemyError as e:
            print("DB ERROR create_user:", e)
            return False


# -------------------------------
# Получение пользователя
# -------------------------------
async def get_user(user_id):
    async with async_session() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        return result.scalar()


# -------------------------------
# Создать посылку (до 100 кг)
# -------------------------------
async def create_package(user_id, track_pdd, description, pvz):
    async with async_session() as session:
        try:
            package = Package(
                user_id=user_id,
                track_pdd=track_pdd,
                description=description,
                pvz=pvz
            )
            session.add(package)
            await session.commit()
            return True

        except SQLAlchemyError as e:
            print("DB ERROR create_package:", e)
            return False


# -------------------------------
# Обновить статус посылки
# -------------------------------
async def update_package_status(id, status):
    async with async_session() as session:
        try:
            stmt = (
                update(Package)
                .where(Package.id == id)
                .values(status=status)
            )
            await session.execute(stmt)
            await session.commit()
            return True

        except SQLAlchemyError as e:
            print("DB ERROR update_package_status:", e)
            return False
