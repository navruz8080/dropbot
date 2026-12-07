"""Админ API Mini App: операции ПВЗ."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from webapp.auth import TelegramUser, get_current_user
from services.admin_access import is_bot_admin
from services import admin_pvz as pvz_svc

router = APIRouter(prefix="/admin/pvz", tags=["admin-pvz"])


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


class ShelfRequest(BaseModel):
    shelf_id: int


class ShelfBatchRequest(BaseModel):
    shelf_id: int
    package_ids: list[int]


class WeightRequest(BaseModel):
    weight: float


class IssueRequest(BaseModel):
    bonus_debit_kg: float = 0


class BulkIssueRequest(BaseModel):
    weight: float
    bonus_debit_kg: float = 0
    package_ids: Optional[list[int]] = None


@router.get("/{pvz_id}/in-transit")
async def pvz_in_transit(pvz_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await pvz_svc.in_transit_boxes(pvz_id)


@router.get("/{pvz_id}/in-stock")
async def pvz_in_stock(pvz_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await pvz_svc.in_stock_boxes(pvz_id)


@router.post("/{pvz_id}/boxes/{box_id}/accept")
async def pvz_accept_box(pvz_id: int, box_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    result = await pvz_svc.accept_box(pvz_id, box_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось принять бокс")
    return result


@router.get("/{pvz_id}/packages")
async def pvz_packages(
    pvz_id: int,
    status: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    return await pvz_svc.list_packages(pvz_id, status=status, q=q)


@router.get("/{pvz_id}/shelves")
async def pvz_shelves(pvz_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await pvz_svc.ensure_shelves(pvz_id)


@router.get("/{pvz_id}/sort/scan")
async def pvz_sort_scan(
    pvz_id: int,
    track: str = Query(..., min_length=3),
    box_id: Optional[int] = Query(None),
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await pvz_svc.scan_for_sort(pvz_id, track, box_id=box_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Посылка не найдена")
    return result


@router.post("/{pvz_id}/sort/place")
async def pvz_sort_place(
    pvz_id: int,
    body: ShelfBatchRequest,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await pvz_svc.put_on_shelf_batch(pvz_id, body.package_ids, body.shelf_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось поставить на полку")
    return result


@router.post("/{pvz_id}/packages/{package_id}/shelf")
async def pvz_put_shelf(
    pvz_id: int,
    package_id: int,
    body: ShelfRequest,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await pvz_svc.put_on_shelf(pvz_id, package_id, body.shelf_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось поставить на полку")
    return result


@router.get("/{pvz_id}/issue/user/{user_id}")
async def pvz_issue_user(
    pvz_id: int,
    user_id: int,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await pvz_svc.user_for_issue(pvz_id, user_id)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("message") or "Не найден")
    return result


@router.post("/{pvz_id}/packages/{package_id}/weight")
async def pvz_set_weight(
    pvz_id: int,
    package_id: int,
    body: WeightRequest,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await pvz_svc.set_weight(pvz_id, package_id, body.weight)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось сохранить вес")
    return result


@router.post("/{pvz_id}/packages/{package_id}/issue")
async def pvz_issue(
    pvz_id: int,
    package_id: int,
    body: IssueRequest,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    result = await pvz_svc.issue_package(pvz_id, package_id, body.bonus_debit_kg)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось выдать")
    return result


@router.post("/{pvz_id}/issue/user/{user_id}")
async def pvz_issue_user_ready(
    pvz_id: int,
    user_id: int,
    body: BulkIssueRequest,
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    items = body.package_ids
    result = await pvz_svc.issue_user_ready(
        pvz_id,
        user_id,
        weight=body.weight,
        bonus_debit_kg=body.bonus_debit_kg,
        package_ids=items,
    )
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message") or "Не удалось выдать")
    return result
