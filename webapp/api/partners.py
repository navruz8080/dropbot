"""Заявка на сотрудничество из профиля."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from services.partner_requests import KINDS, PartnerOpenError, clean_message, create_partner_request
from webapp.auth import TelegramUser, get_current_user

router = APIRouter(prefix="/partners", tags=["partners"])

_MIN_LEN = 10
_MAX_LEN = 800


class PartnerRequestBody(BaseModel):
    kind: str
    message: str


@router.post("")
async def submit_partner_request(body: PartnerRequestBody, user: TelegramUser = Depends(get_current_user)):
    kind = (body.kind or "").strip()
    if kind not in KINDS:
        raise HTTPException(status_code=400, detail="Неизвестный тип заявки")
    message = clean_message(body.message)
    if len(message) < _MIN_LEN:
        raise HTTPException(status_code=400, detail={"code": "partner_short", "message": "Короткое сообщение"})
    if len(message) > _MAX_LEN:
        raise HTTPException(status_code=400, detail={"code": "partner_long", "message": "Слишком длинное сообщение"})
    try:
        saved = await create_partner_request(int(user.id), kind, message)
    except PartnerOpenError:
        raise HTTPException(status_code=409, detail={"code": "partner_open", "message": "Заявка уже есть"})
    return {"ok": True, "id": saved["id"]}
