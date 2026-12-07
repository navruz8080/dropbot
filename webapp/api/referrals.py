"""
API: рефералы и бонусы.
"""
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from datetime import datetime

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"))

from database.db import async_session
from sqlalchemy import text
from webapp.auth import TelegramUser, get_current_user
from services.giveaway import calc_tickets
from services.users import get_user_referrals

router = APIRouter(prefix="/referrals", tags=["referrals"])

# Имя бота: сначала из env, потом из settings таблицы, потом хардкод
_BOT_USERNAME_ENV = os.getenv("BOT_USERNAME", "cargo365plus_bot")


def _make_referral_link(bot_username: str, user_id: int) -> str:
    return f"https://t.me/{bot_username}?start=ref{user_id}"


async def _get_bot_username(session) -> str:
    if _BOT_USERNAME_ENV:
        return _BOT_USERNAME_ENV
    val = (await session.execute(
        text("SELECT value FROM settings WHERE key = 'bot_username'")
    )).scalar()
    return val or "cargo365plus_bot"


class ReferralUser(BaseModel):
    user_id: Optional[int] = None
    full_name: Optional[str]
    username: Optional[str]
    joined_at: Optional[datetime]
    bonus_given: Optional[float] = None
    count_orders: int = 0
    avatar: Optional[str] = None
    face_id: int = 0


class BonusHistoryItem(BaseModel):
    amount: float
    created_at: Optional[datetime]


class ReferralFullInfo(BaseModel):
    bonus_balance: float
    referral_link: str
    referral_count: int
    bot_username: str
    tickets: int
    referrals: list[ReferralUser]
    bonus_history: list[BonusHistoryItem]


@router.get("/info", response_model=ReferralFullInfo)
async def get_referral_info(user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        from services.face_id import ensure_face_column

        await ensure_face_column(session)
        # Баланс
        bonus_balance = (await session.execute(
            text("SELECT bonus_balance FROM users WHERE user_id = :uid"),
            {"uid": user.id}
        )).scalar() or 0

        # Количество рефералов
        ref_count = (await session.execute(
            text("SELECT COUNT(*) FROM users WHERE referral_id = :uid"),
            {"uid": user.id}
        )).scalar() or 0

        bot_username = await _get_bot_username(session)

    ref_rows = await get_user_referrals(user.id)

    # Билеты считаются по порогам: 1, 3, 6, 10, 15, 21 рефералов = 1..6 билетов
    tickets = calc_tickets(int(ref_count))

    return ReferralFullInfo(
        bonus_balance=float(bonus_balance),
        referral_link=_make_referral_link(bot_username, user.id),
        referral_count=int(ref_count),
        bot_username=bot_username,
        tickets=tickets,
        referrals=[
            ReferralUser(
                user_id=r["invited_id"],
                full_name=r["full_name"],
                username=r.get("username"),
                joined_at=r.get("joined_at"),
                bonus_given=float(r["total_bonus"] or 0),
                count_orders=int(r["count_orders"] or 0),
                avatar=r.get("avatar"),
                face_id=int(r.get("face_id") or 0),
            )
            for r in ref_rows
        ],
        bonus_history=[],
    )


@router.get("/list", response_model=list[ReferralUser])
async def get_referrals(user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        rows = (await session.execute(
            text("""
                SELECT full_name, username, created_at
                FROM users WHERE referral_id = :uid
                ORDER BY created_at DESC
            """),
            {"uid": user.id}
        )).fetchall()

    return [
        ReferralUser(full_name=r.full_name, username=r.username, joined_at=r.created_at)
        for r in rows
    ]


@router.get("/bonus-history", response_model=list[BonusHistoryItem])
async def get_bonus_history(user: TelegramUser = Depends(get_current_user)):
    async with async_session() as session:
        rows = (await session.execute(
            text("""
                SELECT amount, description, created_at
                FROM referrals
                WHERE referrer_id = :uid
                ORDER BY created_at DESC LIMIT 50
            """),
            {"uid": user.id}
        )).fetchall()

    return [
        BonusHistoryItem(amount=float(r.amount or 0), description=r.description, created_at=r.created_at)
        for r in rows
    ]
