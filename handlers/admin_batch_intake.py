"""
Пакетная приёмка фото этикеток Иу в Telegram-админке.
"""
from __future__ import annotations

import asyncio
import os
import re
import uuid
from html import escape
from typing import Any

from aiogram import F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile,
)

from handlers.admin import admin_router, _is_admin, _safe_callback_answer
from keyboards.admin_keyboard import admin_main_kb, admin_back_kb, admin_batch_collect_kb
from states import AdminBatchIntake
from database.db import async_session
from sqlalchemy import text as sql_text
from services.admin_packages import (
    admin_add_package_to_user,
    promote_awaiting_package_to_iu_stock,
)
from services.admin_user_lookup import lookup_users_for_package_add
from services.label_intake import (
    IntakeResult,
    intake_day_dir,
    process_batch,
)

_BATCH_CANCEL = {"❌ Отменить", "⬅️ Назад в админ-панель"}
_DESC = "batch_intake"

# Буфер media_group: media_group_id -> list of (file_id, message)
_pending_albums: dict[str, list] = {}
_album_tasks: dict[str, asyncio.Task] = {}


def _result_to_dict(r: IntakeResult) -> dict[str, Any]:
    return {
        "photo_path": r.photo_path,
        "track": r.track,
        "user_id": r.user_id,
        "user_label": r.user_label,
        "user_code": r.user_code,
        "phone_hit": r.phone_hit,
        "confidence": r.confidence,
        "reason": r.reason,
        "ocr_codes": r.ocr_codes,
        "ocr_phones": r.ocr_phones,
        "ocr_raw": (r.ocr_raw or "")[:800],
        "existing_package_id": r.existing_package_id,
        "existing_status": r.existing_status,
        "existing_user_id": r.existing_user_id,
        "action": r.action,
    }


def _dict_to_result(d: dict) -> IntakeResult:
    return IntakeResult(
        photo_path=d.get("photo_path") or "",
        track=d.get("track"),
        user_id=d.get("user_id"),
        user_label=d.get("user_label"),
        user_code=d.get("user_code"),
        phone_hit=d.get("phone_hit"),
        confidence=d.get("confidence") or "low",
        reason=d.get("reason") or "",
        ocr_codes=list(d.get("ocr_codes") or []),
        ocr_phones=list(d.get("ocr_phones") or []),
        ocr_raw=d.get("ocr_raw") or "",
        existing_package_id=d.get("existing_package_id"),
        existing_status=d.get("existing_status"),
        existing_user_id=d.get("existing_user_id"),
        action=d.get("action") or "create",
    )


def _review_keyboard(has_user: bool) -> InlineKeyboardMarkup:
    rows = []
    if has_user:
        rows.append(
            [InlineKeyboardButton(text="✅ Подтвердить", callback_data="bi_confirm")]
        )
    rows.append(
        [InlineKeyboardButton(text="🔍 Сменить пользователя", callback_data="bi_manual")]
    )
    rows.append([InlineKeyboardButton(text="⏭ Пропуск", callback_data="bi_skip")])
    rows.append(
        [InlineKeyboardButton(text="⏹ Закончить проверку", callback_data="bi_stop")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _commit_result(r: IntakeResult) -> dict:
    if not r.track:
        return {"success": False, "message": "Нет трека", "package_id": None, "box_id": None}
    if r.action == "promote_awaiting":
        return await promote_awaiting_package_to_iu_stock(
            track_number=r.track,
            user_id=r.user_id,
        )
    if r.action == "duplicate":
        return {
            "success": False,
            "message": r.reason or "Дубликат",
            "package_id": r.existing_package_id,
            "box_id": None,
        }
    if not r.user_id:
        return {"success": False, "message": "Нет пользователя", "package_id": None, "box_id": None}
    return await admin_add_package_to_user(
        user_id=int(r.user_id),
        track_number=r.track,
        description=_DESC,
    )


async def _save_photo(bot: Bot, file_id: str) -> str:
    day_dir = intake_day_dir()
    name = f"{uuid.uuid4().hex}.jpg"
    path = os.path.join(day_dir, name)
    await bot.download(file_id, destination=path)
    return path


@admin_router.message(F.text == "📷 Пачка Иу")
async def batch_intake_start(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    await state.clear()
    await state.set_state(AdminBatchIntake.collecting_photos)
    await state.update_data(
        bi_paths=[],
        bi_review=[],
        bi_index=0,
        bi_auto_ok=0,
        bi_auto_fail=0,
        bi_skipped=0,
        bi_reviewed_ok=0,
    )
    await message.answer(
        "📷 <b>Пачка Иу</b> — бесплатная пакетная приёмка\n\n"
        "Пришлите фото этикеток (по одному или альбомом).\n"
        "Система найдёт трек (штрихкод) и клиента по коду "
        "<code>KH1 …</code> / <code>SP1 …</code> или по <b>9 цифрам телефона</b>.\n\n"
        "Уверенные привяжутся сразу в «Принят в Китае».\n"
        "Сомнительные — покажу на проверку.\n\n"
        "Когда все фото скинули — нажмите «✅ Готово — обработать».",
        reply_markup=admin_batch_collect_kb(),
        parse_mode="HTML",
    )


@admin_router.message(AdminBatchIntake.collecting_photos, F.text.in_(_BATCH_CANCEL))
async def batch_intake_cancel(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    await state.clear()
    await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())


@admin_router.message(AdminBatchIntake.collecting_photos, F.text == "✅ Готово — обработать")
async def batch_intake_process(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    data = await state.get_data()
    paths = list(data.get("bi_paths") or [])
    if not paths:
        await message.answer(
            "Пока нет фото. Пришлите снимки этикеток, затем снова «Готово».",
            reply_markup=admin_batch_collect_kb(),
        )
        return

    await message.answer(
        f"⏳ Обрабатываю {len(paths)} фото (штрихкод + OCR)…",
        reply_markup=admin_back_kb(),
    )

    results = await process_batch(paths)
    auto_ok = 0
    auto_fail = 0
    review: list[dict] = []

    for r in results:
        if r.confidence == "high" and r.action in ("create", "promote_awaiting") and r.user_id:
            commit = await _commit_result(r)
            if commit.get("success"):
                auto_ok += 1
            else:
                auto_fail += 1
                r.confidence = "low"
                r.reason = f"{r.reason}; авто-ошибка: {commit.get('message')}"
                review.append(_result_to_dict(r))
        else:
            review.append(_result_to_dict(r))

    await state.update_data(
        bi_review=review,
        bi_index=0,
        bi_auto_ok=auto_ok,
        bi_auto_fail=auto_fail,
        bi_skipped=0,
        bi_reviewed_ok=0,
    )

    summary = (
        f"✅ Авто-привязано: <b>{auto_ok}</b>\n"
        f"❌ Авто-ошибки: <b>{auto_fail}</b>\n"
        f"👀 На проверку: <b>{len(review)}</b>"
    )
    await message.answer(summary, parse_mode="HTML", reply_markup=admin_back_kb())

    if not review:
        await state.clear()
        await message.answer("Готово — всё обработано автоматически.", reply_markup=admin_main_kb())
        return

    await state.set_state(AdminBatchIntake.reviewing)
    await _show_review_item(message, state)


@admin_router.message(AdminBatchIntake.collecting_photos, F.photo)
async def batch_intake_photo(message: Message, state: FSMContext, bot: Bot):
    if not _is_admin(message.from_user):
        return

    file_id = message.photo[-1].file_id
    mgid = message.media_group_id

    if mgid:
        bucket = _pending_albums.setdefault(mgid, [])
        bucket.append((file_id, message.chat.id, message.from_user.id))

        old = _album_tasks.get(mgid)
        if old and not old.done():
            old.cancel()

        async def _flush_album(group_id: str):
            await asyncio.sleep(1.2)
            items = _pending_albums.pop(group_id, [])
            _album_tasks.pop(group_id, None)
            if not items:
                return
            # state привязан к этому хендлеру; сохраняем через переданный state
            data = await state.get_data()
            paths = list(data.get("bi_paths") or [])
            for fid, _chat, _uid in items:
                try:
                    paths.append(await _save_photo(bot, fid))
                except Exception as e:
                    print(f"[batch_intake] save album photo: {e}")
            await state.update_data(bi_paths=paths)
            try:
                await message.answer(
                    f"📷 В пачке: <b>{len(paths)}</b> фото. Ещё или «✅ Готово — обработать».",
                    parse_mode="HTML",
                    reply_markup=admin_batch_collect_kb(),
                )
            except Exception:
                pass

        _album_tasks[mgid] = asyncio.create_task(_flush_album(mgid))
        return

    try:
        path = await _save_photo(bot, file_id)
    except Exception as e:
        await message.answer(f"❌ Не удалось сохранить фото: {e}", reply_markup=admin_batch_collect_kb())
        return

    data = await state.get_data()
    paths = list(data.get("bi_paths") or [])
    paths.append(path)
    await state.update_data(bi_paths=paths)
    await message.answer(
        f"📷 В пачке: <b>{len(paths)}</b> фото. Ещё или «✅ Готово — обработать».",
        parse_mode="HTML",
        reply_markup=admin_batch_collect_kb(),
    )


@admin_router.message(AdminBatchIntake.collecting_photos)
async def batch_intake_collect_other(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    await message.answer(
        "Пришлите фото этикеток или нажмите «✅ Готово — обработать».",
        reply_markup=admin_batch_collect_kb(),
    )


async def _show_review_item(message: Message, state: FSMContext):
    data = await state.get_data()
    review = list(data.get("bi_review") or [])
    idx = int(data.get("bi_index") or 0)

    if idx >= len(review):
        await _finish_batch(message, state)
        return

    item = review[idx]
    r = _dict_to_result(item)
    total = len(review)
    track = escape(str(r.track or "—"))
    user_part = escape(str(r.user_label or "не найден"))
    codes = ", ".join(r.ocr_codes) or "—"
    phones = ", ".join(f"…{p}" for p in r.ocr_phones) or "—"
    reason = escape(str(r.reason or ""))

    caption = (
        f"👀 Проверка <b>{idx + 1}/{total}</b>\n"
        f"📦 Трек: <code>{track}</code>\n"
        f"👤 Клиент: {user_part}\n"
        f"🏷 Коды OCR: <code>{escape(codes)}</code>\n"
        f"📞 Тел. OCR: <code>{escape(phones)}</code>\n"
        f"⚙️ {escape(str(r.action))} · {reason}"
    )
    raw_snip = (r.ocr_raw or "").strip()
    if raw_snip:
        # Короткий фрагмент сырого OCR — чтобы видеть, что вообще прочиталось
        snip = escape(re.sub(r"\s+", " ", raw_snip)[:180])
        caption += f"\n📝 OCR: <i>{snip}</i>"

    if not r.track:
        caption += (
            "\n\n⚠️ Трек не распознан. Пришлите <b>трек-номер текстом</b>, "
            "затем нажмите «Подтвердить»."
        )
    elif not r.user_id:
        caption += "\n\n⚠️ Клиент не найден — «Сменить пользователя» или пропуск."

    can_confirm = bool(r.user_id) and bool(r.track) and r.action != "duplicate"
    kb = _review_keyboard(can_confirm)
    path = r.photo_path
    try:
        if path and os.path.isfile(path):
            await message.answer_photo(
                FSInputFile(path),
                caption=caption,
                parse_mode="HTML",
                reply_markup=kb,
            )
            return
    except Exception as e:
        print(f"[batch_intake] show photo: {e}")

    await message.answer(caption, parse_mode="HTML", reply_markup=kb)


async def _finish_batch(message: Message, state: FSMContext):
    data = await state.get_data()
    auto_ok = int(data.get("bi_auto_ok") or 0)
    auto_fail = int(data.get("bi_auto_fail") or 0)
    reviewed_ok = int(data.get("bi_reviewed_ok") or 0)
    skipped = int(data.get("bi_skipped") or 0)
    await state.clear()
    await message.answer(
        "🏁 <b>Пачка Иу завершена</b>\n\n"
        f"✅ Авто: {auto_ok}\n"
        f"✅ После проверки: {reviewed_ok}\n"
        f"⏭ Пропущено: {skipped}\n"
        f"❌ Авто-ошибки: {auto_fail}",
        parse_mode="HTML",
        reply_markup=admin_main_kb(),
    )


async def _advance_review(message: Message, state: FSMContext):
    data = await state.get_data()
    idx = int(data.get("bi_index") or 0) + 1
    await state.update_data(bi_index=idx)
    await _show_review_item(message, state)


@admin_router.message(AdminBatchIntake.reviewing, F.text)
async def batch_review_track_text(message: Message, state: FSMContext):
    """Если трек не распознан — админ может прислать его текстом."""
    if not _is_admin(message.from_user):
        return
    txt = (message.text or "").strip()
    if txt in _BATCH_CANCEL or txt == "✅ Готово — обработать":
        await state.clear()
        await message.answer("🔐 Админ-панель", reply_markup=admin_main_kb())
        return
    # похоже на трек: цифры/латиница, длина ≥ 8
    compact = re.sub(r"\s+", "", txt)
    if not re.fullmatch(r"[A-Za-z0-9\-]{8,30}", compact):
        await message.answer(
            "Сейчас можно прислать трек-номер текстом, либо кнопки под фото.",
            reply_markup=admin_back_kb(),
        )
        return

    data = await state.get_data()
    review = list(data.get("bi_review") or [])
    idx = int(data.get("bi_index") or 0)
    if idx >= len(review):
        await _finish_batch(message, state)
        return
    item = dict(review[idx])
    item["track"] = compact
    if item.get("action") == "skip":
        item["action"] = "create"
    item["reason"] = (item.get("reason") or "") + "; трек введён вручную"
    review[idx] = item
    await state.update_data(bi_review=review)
    await message.answer(
        f"📦 Трек сохранён: <code>{escape(compact)}</code>\n"
        "Нажмите «✅ Подтвердить», если клиент верный.",
        parse_mode="HTML",
        reply_markup=admin_back_kb(),
    )
    await _show_review_item(message, state)


@admin_router.callback_query(AdminBatchIntake.reviewing, F.data == "bi_confirm")
async def batch_review_confirm(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    data = await state.get_data()
    review = list(data.get("bi_review") or [])
    idx = int(data.get("bi_index") or 0)
    if idx >= len(review):
        await _safe_callback_answer(callback, "Готово")
        await _finish_batch(callback.message, state)
        return

    r = _dict_to_result(review[idx])
    if not r.user_id or not r.track:
        await _safe_callback_answer(callback, "Нет user/трека", show_alert=True)
        return

    # duplicate confirm doesn't create
    if r.action == "duplicate":
        await _safe_callback_answer(callback, "Это дубликат", show_alert=True)
        return

    commit = await _commit_result(r)
    if not commit.get("success"):
        await _safe_callback_answer(callback, str(commit.get("message") or "Ошибка")[:180], show_alert=True)
        return

    reviewed_ok = int(data.get("bi_reviewed_ok") or 0) + 1
    await state.update_data(bi_reviewed_ok=reviewed_ok)
    await _safe_callback_answer(callback, "Привязано")
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await callback.message.answer(
        f"✅ <code>{escape(str(r.track))}</code> → {escape(str(r.user_label or r.user_id))}",
        parse_mode="HTML",
    )
    await _advance_review(callback.message, state)


@admin_router.callback_query(AdminBatchIntake.reviewing, F.data == "bi_skip")
async def batch_review_skip(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    data = await state.get_data()
    skipped = int(data.get("bi_skipped") or 0) + 1
    await state.update_data(bi_skipped=skipped)
    await _safe_callback_answer(callback, "Пропуск")
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await _advance_review(callback.message, state)


@admin_router.callback_query(AdminBatchIntake.reviewing, F.data == "bi_stop")
async def batch_review_stop(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    await _safe_callback_answer(callback)
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await _finish_batch(callback.message, state)


@admin_router.callback_query(AdminBatchIntake.reviewing, F.data == "bi_manual")
async def batch_review_manual(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    await state.set_state(AdminBatchIntake.manual_user)
    await _safe_callback_answer(callback)
    await callback.message.answer(
        "🔍 Отправьте <b>код</b> / телефон (9+ цифр) / ID / ФИО пользователя:\n"
        "Или «❌ Отменить» чтобы вернуться к карточке.",
        parse_mode="HTML",
        reply_markup=admin_back_kb(),
    )


@admin_router.message(AdminBatchIntake.manual_user, F.text.in_(_BATCH_CANCEL))
async def batch_manual_cancel(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    await state.set_state(AdminBatchIntake.reviewing)
    await message.answer("Возврат к проверке.", reply_markup=admin_back_kb())
    await _show_review_item(message, state)


@admin_router.message(AdminBatchIntake.manual_user)
async def batch_manual_search(message: Message, state: FSMContext):
    if not _is_admin(message.from_user):
        return
    term = (message.text or "").strip()
    if not term:
        await message.answer("Введите запрос или «❌ Отменить».", reply_markup=admin_back_kb())
        return

    async with async_session() as session:
        users = await lookup_users_for_package_add(session, term)

    if not users:
        await message.answer("❌ Не найдено. Другой запрос?", reply_markup=admin_back_kb())
        return

    if len(users) > 1:
        lines = []
        kb_rows = []
        for u in users[:10]:
            uid = int(u[0])
            fn = escape(str(u[1] or "Нет ФИО"))
            ph = escape(str(u[2] or ""))
            code = escape(str(u[4])) if len(u) > 4 and u[4] else ""
            lines.append(f"• {code or '—'} | {fn} | {ph}")
            kb_rows.append(
                [
                    InlineKeyboardButton(
                        text=f"{(u[4] or u[1] or uid)}"[:40],
                        callback_data=f"bi_pick_{uid}",
                    )
                ]
            )
        kb_rows.append(
            [InlineKeyboardButton(text="↩️ Назад", callback_data="bi_manual_back")]
        )
        await message.answer(
            "Найдено несколько — выберите:\n" + "\n".join(lines),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
            parse_mode="HTML",
        )
        return

    u = users[0]
    await _apply_manual_user(message, state, int(u[0]), u)


@admin_router.callback_query(AdminBatchIntake.manual_user, F.data.startswith("bi_pick_"))
async def batch_manual_pick(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    try:
        uid = int(callback.data.replace("bi_pick_", "", 1))
    except ValueError:
        await _safe_callback_answer(callback)
        return
    async with async_session() as session:
        row = (
            await session.execute(
                sql_text(
                    """
                    SELECT user_id, full_name, phone, pvz_id, user_code
                    FROM users WHERE user_id = :uid
                    """
                ),
                {"uid": uid},
            )
        ).first()
    if not row:
        await _safe_callback_answer(callback, "Не найден", show_alert=True)
        return
    await _safe_callback_answer(callback)
    await _apply_manual_user(callback.message, state, uid, row)


@admin_router.callback_query(AdminBatchIntake.manual_user, F.data == "bi_manual_back")
async def batch_manual_back(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user):
        await _safe_callback_answer(callback)
        return
    await state.set_state(AdminBatchIntake.reviewing)
    await _safe_callback_answer(callback)
    await _show_review_item(callback.message, state)


async def _apply_manual_user(message: Message, state: FSMContext, uid: int, row) -> None:
    data = await state.get_data()
    review = list(data.get("bi_review") or [])
    idx = int(data.get("bi_index") or 0)
    if idx >= len(review):
        await state.set_state(AdminBatchIntake.reviewing)
        await _finish_batch(message, state)
        return

    item = dict(review[idx])
    name = row[1] or f"ID {uid}"
    code = row[4] or ""
    phone = row[2] or ""
    label = f"{code} · {name}" if code else f"{name} · {phone}"
    item["user_id"] = uid
    item["user_label"] = label
    item["user_code"] = code
    item["confidence"] = "low"
    item["reason"] = (item.get("reason") or "") + "; вручную выбран пользователь"
    if item.get("action") == "skip":
        item["action"] = "create"
    if (
        item.get("existing_status")
        and str(item.get("existing_status")).upper() == "AWAITING_IU"
        and item.get("existing_user_id") in (None, uid)
    ):
        item["action"] = "promote_awaiting"
    review[idx] = item
    await state.update_data(bi_review=review)
    await state.set_state(AdminBatchIntake.reviewing)

    r = _dict_to_result(item)
    if not r.track:
        await message.answer(
            "Пользователь выбран, но трек не распознан — укажите трек вручную пока нельзя. Пропуск.",
            reply_markup=admin_back_kb(),
        )
        skipped = int(data.get("bi_skipped") or 0) + 1
        await state.update_data(bi_skipped=skipped)
        await _advance_review(message, state)
        return

    # сразу коммитим после ручного выбора
    if r.action == "duplicate" and r.existing_user_id and int(r.existing_user_id) != uid:
        await message.answer(
            f"⚠️ Трек уже есть у другого user_id={r.existing_user_id}. Пропуск.",
            reply_markup=admin_back_kb(),
        )
        skipped = int(data.get("bi_skipped") or 0) + 1
        await state.update_data(bi_skipped=skipped)
        await _advance_review(message, state)
        return

    if r.action == "duplicate" and str(r.existing_status or "").upper() != "AWAITING_IU":
        await message.answer(
            f"⚠️ Дубликат (status={r.existing_status}). Пропуск.",
            reply_markup=admin_back_kb(),
        )
        skipped = int(data.get("bi_skipped") or 0) + 1
        await state.update_data(bi_skipped=skipped)
        await _advance_review(message, state)
        return

    commit = await _commit_result(r)
    if commit.get("success"):
        reviewed_ok = int(data.get("bi_reviewed_ok") or 0) + 1
        await state.update_data(bi_reviewed_ok=reviewed_ok)
        await message.answer(
            f"✅ <code>{escape(str(r.track))}</code> → {escape(label)}",
            parse_mode="HTML",
            reply_markup=admin_back_kb(),
        )
    else:
        await message.answer(
            f"❌ {escape(str(commit.get('message')))}",
            parse_mode="HTML",
            reply_markup=admin_back_kb(),
        )
    await _advance_review(message, state)
