"""Один ответ для главной мини-аппа вместо шести отдельных запросов."""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder

from webapp.auth import TelegramUser, get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/home", tags=["home"])


async def _safe(label: str, coro):
    try:
        return await coro
    except Exception:
        logger.exception("home %s", label)
        return None


async def _rates():
    from services.eskhata_rates import get_eskhata_rates

    try:
        return await get_eskhata_rates()
    except Exception:
        logger.exception("home rates")
        return None


@router.get("")
async def home_screen(user: TelegramUser = Depends(get_current_user)):
    from webapp.api.market import whoami
    from webapp.api.packages import get_active
    from webapp.api.referrals import get_referral_info
    from webapp.api.reviews import get_reviewable_packages
    from webapp.api.user import get_profile

    profile, referrals, market, packages, rates, reviewable = await asyncio.gather(
        get_profile(user),
        _safe("referrals", get_referral_info(user)),
        _safe("market", whoami(user)),
        _safe("packages", get_active(None, user)),
        _rates(),
        _safe("reviewable", get_reviewable_packages(user)),
    )
    return {
        "user": jsonable_encoder(profile),
        "referrals": jsonable_encoder(referrals),
        "market": jsonable_encoder(market),
        "packages": jsonable_encoder(packages) or [],
        "rates": jsonable_encoder(rates),
        "reviewable": jsonable_encoder(reviewable) or [],
    }
