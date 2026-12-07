"""Публичный курс Банка Эсхата для карточки на главной. Без авторизации."""
import logging

from fastapi import APIRouter, HTTPException

from services.eskhata_rates import get_eskhata_rates

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/rates", tags=["rates"])


@router.get("")
async def official_rates():
    try:
        return await get_eskhata_rates()
    except Exception:
        logger.exception("eskhata rates unavailable")
        raise HTTPException(status_code=503, detail="rates unavailable") from None
