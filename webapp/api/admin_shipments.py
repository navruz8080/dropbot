"""Расходы поставки: несколько боксов одним вывозом и Excel-отчёт."""
import os

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from services.admin_access import is_bot_admin
from services.shipment_report import ShipmentInputError
from services.shipments import (
    delete_shipment,
    get_shipment,
    list_shipments,
    pick_boxes,
    save_shipment,
    write_report_file,
)
from webapp.api.admin_reports import _send_xlsx_to_chat
from webapp.auth import TelegramUser, get_current_user

router = APIRouter(prefix="/admin/shipments", tags=["admin-shipments"])


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


class ExtraIn(BaseModel):
    title: str = ""
    amount: float = 0


class ShipmentIn(BaseModel):
    box_ids: list[int]
    places: int = 0
    rate_per_place: float = 0
    weight_kg: float = 0
    rate_per_kg: float = 0
    internal_delivery: float = 0
    local_cost: float | None = None
    extras: list[ExtraIn] = []


def _payload(body: ShipmentIn) -> dict:
    return body.model_dump()


@router.get("")
async def shipments_list(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await list_shipments()


@router.get("/pick")
async def shipments_pick(
    shipment_id: int | None = None,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    return await pick_boxes(shipment_id)


@router.post("/report/send")
async def shipments_report_send(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    try:
        path = await write_report_file()
    except ShipmentInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    filename = os.path.basename(path)
    await _send_xlsx_to_chat(user.id, path, filename, "Расходы по поставкам")
    return {"ok": True, "filename": filename}


@router.get("/{shipment_id}")
async def shipments_get(shipment_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    row = await get_shipment(shipment_id)
    if not row:
        raise HTTPException(status_code=404, detail="Поставка не найдена")
    return row


@router.post("")
async def shipments_create(body: ShipmentIn, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    try:
        return await save_shipment(_payload(body), user.id)
    except ShipmentInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.put("/{shipment_id}")
async def shipments_update(
    shipment_id: int,
    body: ShipmentIn,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    try:
        return await save_shipment(_payload(body), user.id, shipment_id)
    except LookupError:
        raise HTTPException(status_code=404, detail="Поставка не найдена") from None
    except ShipmentInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.delete("/{shipment_id}")
async def shipments_delete(shipment_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    try:
        await delete_shipment(shipment_id)
    except LookupError:
        raise HTTPException(status_code=404, detail="Поставка не найдена") from None
    return {"ok": True}
