from sqlalchemy import text

async def get_pvz_id_by_name(session, pvz_name: str):
    """
    Возвращает ID открытого ПВЗ по названию.
    """
    result = await session.execute(
        text(
            """
            SELECT id FROM pvz
            WHERE name = :name AND COALESCE(is_active, TRUE)
            """
        ),
        {"name": pvz_name},
    )
    return result.scalar_one_or_none()
