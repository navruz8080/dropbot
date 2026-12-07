"""Админ: живой статус двери своего ПВЗ."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from services.admin_access import is_bot_admin
from services.pvz_presence import list_doors, set_door
from webapp.auth import TelegramUser, get_current_user

router = APIRouter(prefix="/admin", tags=["admin-door"])


class DoorUpdate(BaseModel):
    presence: str
    minutes: Optional[int] = None


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


@router.get("/door")
async def admin_door_list(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await list_doors(user.id)


@router.patch("/door/{pvz_id}")
async def admin_door_set(
    pvz_id: int,
    body: DoorUpdate,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await set_door(user.id, pvz_id, body.presence, body.minutes)
    if result.get("ok"):
        return result["door"]
    code = {"forbidden": 403, "not_found": 404}.get(result.get("error"), 400)
    raise HTTPException(status_code=code, detail=result.get("message") or "Не удалось сохранить")
