"""
Миграция: создаёт таблицу market_listings (раздел «Маркет» в мини-аппе).
Запуск: python migrate_market.py
Безопасно запускать повторно (CREATE TABLE IF NOT EXISTS).
"""
import asyncio
import sys

if hasattr(sys.stdout, "reconfigure") and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from database.db import async_session

DDL = [
    """
    CREATE TABLE IF NOT EXISTS market_listings (
        id SERIAL PRIMARY KEY,
        user_id BIGINT REFERENCES users(user_id),
        title VARCHAR(140) NOT NULL,
        description TEXT,
        price NUMERIC(12,2),
        currency VARCHAR(8) DEFAULT 'TJS',
        category VARCHAR(40),
        contact VARCHAR(160),
        photos TEXT DEFAULT '[]',
        status VARCHAR(20) NOT NULL DEFAULT 'pending',
        reject_reason TEXT,
        created_at TIMESTAMP DEFAULT NOW(),
        updated_at TIMESTAMP DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_market_listings_status ON market_listings(status)",
    "CREATE INDEX IF NOT EXISTS idx_market_listings_user ON market_listings(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_market_listings_created_at ON market_listings(created_at DESC)",
    "ALTER TABLE market_listings ADD COLUMN IF NOT EXISTS city VARCHAR(20)",
    "ALTER TABLE market_listings ADD COLUMN IF NOT EXISTS condition VARCHAR(16)",
    """
    CREATE TABLE IF NOT EXISTS market_seller_reviews (
        id SERIAL PRIMARY KEY,
        seller_id BIGINT NOT NULL REFERENCES users(user_id),
        author_id BIGINT NOT NULL REFERENCES users(user_id),
        rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
        body TEXT,
        created_at TIMESTAMP DEFAULT NOW(),
        updated_at TIMESTAMP DEFAULT NOW(),
        UNIQUE (seller_id, author_id)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_market_seller_reviews_seller
    ON market_seller_reviews(seller_id)
    """,
]


async def main():
    from sqlalchemy import text
    async with async_session() as session:
        for stmt in DDL:
            await session.execute(text(stmt))
        await session.commit()
    print("✅ Таблица market_listings готова.")


if __name__ == "__main__":
    asyncio.run(main())
