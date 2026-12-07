"""
API: конкурс (giveaway).
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"))

from database.db import async_session
from sqlalchemy import text
from webapp.auth import TelegramUser, get_current_user
from services.giveaway import (
    calc_tickets, next_threshold, get_referral_count,
    is_participant, add_participant, get_participant_instagram,
    auto_enroll_referral_participant,
    GIVEAWAY_END_DT, TICKET_THRESHOLDS,
    GIVEAWAY_PRIZES_HEADLINE, GIVEAWAY_PRIZES_SUBTITLE,
    GIVEAWAY_INSTAGRAM_URL, is_giveaway_closed,
)
from datetime import datetime, timezone

_BOT_USERNAME_ENV = os.getenv("BOT_USERNAME", "cargo365plus_bot")

router = APIRouter(prefix="/giveaway", tags=["giveaway"])


class GiveawayStatus(BaseModel):
    is_active: bool
    days_left: int
    total_participants: int
    ref_count: int
    my_invites: int
    tickets: int
    my_tickets: int
    next_threshold: Optional[int]
    is_participant: bool
    instagram: Optional[str]
    thresholds: list[int]
    bot_username: str
    referral_link: str
    prizes_headline: str
    prizes_subtitle: str
    results_url: str


class JoinRequest(BaseModel):
    instagram: Optional[str] = None


@router.get("/status", response_model=GiveawayStatus)
async def get_status(user: TelegramUser = Depends(get_current_user)):
    now = datetime.now(timezone.utc)
    days_left = max(0, (GIVEAWAY_END_DT - now).days)
    is_active = (days_left >= 0 and now < GIVEAWAY_END_DT) and (not is_giveaway_closed(now))

    ref_count = await get_referral_count(user.id)
    tickets = calc_tickets(ref_count)
    nxt = next_threshold(ref_count)
    already_in = await is_participant(user.id)

    # Автоматически добавляем в участников тех, кто пригласил >= 1 друга,
    # но не нажал "Участвовать".
    if is_active and (not already_in) and ref_count >= 1:
        try:
            await auto_enroll_referral_participant(user.id, min_referrals=1)
            already_in = True
        except Exception:
            pass

    instagram = await get_participant_instagram(user.id) if already_in else None

    async with async_session() as session:
        total = (await session.execute(
            text("SELECT COUNT(*) FROM giveaway_participants")
        )).scalar() or 0

        if _BOT_USERNAME_ENV:
            bot_username = _BOT_USERNAME_ENV
        else:
            bot_username = (await session.execute(
                text("SELECT value FROM settings WHERE key = 'bot_username'")
            )).scalar() or "cargo365plus_bot"

    referral_link = f"https://t.me/{bot_username}?start=ref{user.id}"

    return GiveawayStatus(
        is_active=is_active,
        days_left=days_left,
        total_participants=int(total),
        ref_count=ref_count,
        my_invites=ref_count,
        tickets=tickets,
        my_tickets=tickets,
        next_threshold=nxt,
        is_participant=already_in,
        instagram=instagram if instagram else None,
        thresholds=TICKET_THRESHOLDS,
        bot_username=bot_username,
        referral_link=referral_link,
        prizes_headline=GIVEAWAY_PRIZES_HEADLINE,
        prizes_subtitle=GIVEAWAY_PRIZES_SUBTITLE,
        results_url=GIVEAWAY_INSTAGRAM_URL,
    )


@router.post("/join")
async def join_giveaway(body: Optional[JoinRequest] = None, user: TelegramUser = Depends(get_current_user)):
    ref_count = await get_referral_count(user.id)
    if ref_count < 1:
        raise HTTPException(status_code=403, detail="Нужно пригласить хотя бы 1 друга")

    ig = ""
    if body and body.instagram:
        ig = body.instagram.strip().lstrip("@")

    added = await add_participant(user.id, ig or "")
    if not added:
        raise HTTPException(status_code=409, detail="Вы уже участвуете в конкурсе")

    return {"ok": True}
