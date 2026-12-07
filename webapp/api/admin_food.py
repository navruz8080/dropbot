"""Админка заведений: вывеска и меню."""
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from services.admin_access import is_bot_admin
from services.food_menu import (
    FoodInputError,
    add_dish,
    create_venue,
    delete_dish,
    delete_venue,
    get_venue,
    list_venues,
    media_path,
    save_photo,
)
from webapp.auth import TelegramUser, get_current_user

router = APIRouter(prefix="/admin/food", tags=["admin-food"])


def _require_admin(user: TelegramUser) -> None:
    if not is_bot_admin(user):
        raise HTTPException(status_code=403, detail="Только для администратора")


async def _read_photo(photo: UploadFile | None) -> str | None:
    if photo is None or not photo.filename:
        return None
    data = await photo.read()
    return save_photo(data, photo.filename)


@router.get("/venues")
async def food_venues(user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    return await list_venues()


@router.get("/venues/{venue_id}")
async def food_venue(venue_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    row = await get_venue(venue_id)
    if not row:
        raise HTTPException(status_code=404, detail="Заведение не найдено")
    return row


@router.post("/venues")
async def food_venue_create(
    name: str = Form(...),
    photo: UploadFile | None = File(None),
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    try:
        return await create_venue(name, await _read_photo(photo))
    except FoodInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.delete("/venues/{venue_id}")
async def food_venue_delete(venue_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    try:
        await delete_venue(venue_id)
    except LookupError:
        raise HTTPException(status_code=404, detail="Заведение не найдено") from None
    return {"ok": True}


@router.post("/venues/{venue_id}/dishes")
async def food_dish_create(
    venue_id: int,
    name: str = Form(...),
    price: str = Form(...),
    photo: UploadFile | None = File(None),
    user: TelegramUser = Depends(get_current_user),
):
    _require_admin(user)
    try:
        return await add_dish(venue_id, name, price, await _read_photo(photo))
    except LookupError:
        raise HTTPException(status_code=404, detail="Заведение не найдено") from None
    except FoodInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


@router.delete("/dishes/{dish_id}")
async def food_dish_delete(dish_id: int, user: TelegramUser = Depends(get_current_user)):
    _require_admin(user)
    try:
        await delete_dish(dish_id)
    except LookupError:
        raise HTTPException(status_code=404, detail="Блюдо не найдено") from None
    return {"ok": True}


@router.get("/media/{name}")
async def food_media(name: str):
    try:
        path = media_path(name)
    except FoodInputError:
        raise HTTPException(status_code=400, detail="Некорректное имя файла") from None
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(path)
