"""Расчёт поставки и Excel-отчёт.

Место — коробка, число мест вводят вручную. Вес и цена за кг тоже вводятся,
вес посылок только подсказка. Несколько поставок идут в одном файле друг под другом.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

_RATE = Decimal("0.0001")
_MONEY = Decimal("0.01")
_KG = Decimal("0.001")
_MAX = Decimal("1000000")
_ALLOWED = frozenset({"CLOSED", "IN_TRANSIT", "AT_PVZ"})

_NAVY = PatternFill("solid", fgColor="1F4E79")
_BAND = PatternFill("solid", fgColor="2B5CE6")
_TOTAL = PatternFill("solid", fgColor="E8EEF8")
_HEAD = PatternFill("solid", fgColor="F3F6FB")
_WHITE = Font(bold=True, color="FFFFFF", size=12)
_BOLD = Font(bold=True, size=11)
_THIN = Border(
    left=Side(style="thin", color="D9DEE8"),
    right=Side(style="thin", color="D9DEE8"),
    top=Side(style="thin", color="D9DEE8"),
    bottom=Side(style="thin", color="D9DEE8"),
)


class ShipmentInputError(ValueError):
    pass


def _num(value, quantum: Decimal) -> Decimal:
    if value is None or value == "":
        return Decimal("0").quantize(quantum)
    try:
        raw = Decimal(str(value).replace(",", ".").strip() or "0")
    except InvalidOperation as exc:
        raise ShipmentInputError("Сумма должна быть числом") from exc
    if raw < 0:
        raise ShipmentInputError("Сумма не может быть отрицательной")
    if raw > _MAX:
        raise ShipmentInputError("Слишком большая сумма")
    return raw.quantize(quantum, rounding=ROUND_HALF_UP)


def _f(value: Decimal) -> float:
    return float(value)


def _places(value) -> int:
    if value is None or value == "":
        return 0
    try:
        raw = Decimal(str(value).replace(",", ".").strip() or "0")
    except InvalidOperation as exc:
        raise ShipmentInputError("Количество мест должно быть числом") from exc
    if raw < 0 or raw > _MAX or raw != raw.to_integral_value():
        raise ShipmentInputError("Количество мест — целое число коробок")
    return int(raw)


def normalize_shipment(raw: dict) -> dict:
    """Поля поставки. Количество мест берётся только из ввода, не из посылок."""
    box_ids: list[int] = []
    for item in raw.get("box_ids") or []:
        try:
            box_id = int(item)
        except (TypeError, ValueError) as exc:
            raise ShipmentInputError("Некорректный бокс") from exc
        if box_id not in box_ids:
            box_ids.append(box_id)
    if not box_ids:
        raise ShipmentInputError("Выберите хотя бы один бокс")

    extras = []
    for item in raw.get("extras") or []:
        title = str((item or {}).get("title") or "").strip()
        amount = _num((item or {}).get("amount"), _MONEY)
        if not title and amount == 0:
            continue
        if not title:
            raise ShipmentInputError("У доп. расхода нужно название")
        extras.append({"title": title[:80], "amount": amount})

    local = raw.get("local_cost")
    return {
        "box_ids": box_ids,
        "places": _places(raw.get("places")),
        "rate_per_place": _num(raw.get("rate_per_place"), _RATE),
        "weight_kg": _num(raw.get("weight_kg"), _KG),
        "rate_per_kg": _num(raw.get("rate_per_kg"), _RATE),
        "internal_delivery": _num(raw.get("internal_delivery"), _MONEY),
        "local_cost": None if local is None or local == "" else _num(local, _MONEY),
        "extras": extras,
    }


def check_boxes(found: list[dict], requested: list[int], taken: set[int]) -> None:
    by_id = {int(row["id"]): row for row in found}
    missing = [str(box_id) for box_id in requested if box_id not in by_id]
    if missing:
        raise ShipmentInputError("Бокс не найден")
    for box_id in requested:
        row = by_id[box_id]
        status = (row.get("status") or "").strip().upper()
        if status not in _ALLOWED:
            code = row.get("box_code") or box_id
            raise ShipmentInputError(f"{code} ещё открыт. В поставку берутся закрытые боксы")
        if box_id in taken:
            code = row.get("box_code") or box_id
            raise ShipmentInputError(f"{code} уже в другой поставке")


def _money(value: Decimal) -> Decimal:
    return value.quantize(_MONEY, rounding=ROUND_HALF_UP)


def present(shipment: dict) -> dict:
    places = int(shipment.get("places") or 0)
    per_place = _num(shipment.get("rate_per_place"), _RATE)
    weight = _num(shipment.get("weight_kg"), _KG)
    per_kg = _num(shipment.get("rate_per_kg"), _RATE)
    internal = _num(shipment.get("internal_delivery"), _MONEY)
    extras_in = shipment.get("extras") or []
    extras = [
        {"title": str(item.get("title") or "").strip(), "amount": _f(_num(item.get("amount"), _MONEY))}
        for item in extras_in
        if str(item.get("title") or "").strip()
    ]
    places_sum = _money(Decimal(places) * per_place)
    kg_sum = _money(weight * per_kg)
    extras_sum = _money(sum((_num(item["amount"], _MONEY) for item in extras), Decimal("0")))
    before = _money(places_sum + kg_sum + internal + extras_sum)
    local_raw = shipment.get("local_cost")
    local = None if local_raw is None or local_raw == "" else _num(local_raw, _MONEY)
    total = _money(before + local) if local is not None else before
    created = shipment.get("created_at")
    return {
        "id": shipment.get("id"),
        "created_at": created.isoformat() if hasattr(created, "isoformat") else created,
        "places": places,
        "rate_per_place": _f(per_place),
        "weight_kg": _f(weight),
        "rate_per_kg": _f(per_kg),
        "internal_delivery": _f(internal),
        "places_sum": _f(places_sum),
        "kg_sum": _f(kg_sum),
        "extras_sum": _f(extras_sum),
        "before_local": _f(before),
        "local_cost": None if local is None else _f(local),
        "local_pending": local is None,
        "total": _f(total),
        "boxes": list(shipment.get("boxes") or []),
        "extras": extras,
    }


def _date_label(raw) -> str:
    if hasattr(raw, "strftime"):
        return raw.strftime("%d.%m.%Y")
    text = str(raw or "")
    if len(text) >= 10 and text[4] == "-":
        year, month, day = text[:10].split("-")
        return f"{day}.{month}.{year}"
    return text


def build_report_xlsx(shipments: list[dict]) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Поставки"
    sheet.page_setup.orientation = "portrait"
    sheet.page_setup.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_margins.left = 0.5
    sheet.page_margins.right = 0.5
    sheet.oddHeader.left.text = "Drop · расходы по поставкам"
    for index, width in enumerate((38, 16, 18, 18), 1):
        sheet.column_dimensions[get_column_letter(index)].width = width

    row = 1
    sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
    title = sheet.cell(row, 1, "Расходы по поставкам")
    title.font = Font(bold=True, color="FFFFFF", size=16)
    title.fill = _NAVY
    title.alignment = Alignment(horizontal="left", vertical="center")
    for col in range(1, 5):
        sheet.cell(row, col).fill = _NAVY
    sheet.row_dimensions[row].height = 28
    row += 2

    grand = Decimal("0")
    for shipment in shipments:
        view = present(shipment)
        grand += _num(view["total"], _MONEY)
        row = _write_shipment(sheet, row, view)
        row += 2

    if shipments:
        _label(sheet, row, 1, "Всего по отчёту", bold=True, fill=_TOTAL)
        cell = sheet.cell(row, 4, float(grand))
        cell.number_format = '#,##0.00'
        cell.font = _BOLD
        cell.fill = _TOTAL
        cell.border = _THIN
        sheet.cell(row, 2).fill = _TOTAL
        sheet.cell(row, 2).border = _THIN
        sheet.cell(row, 3).fill = _TOTAL
        sheet.cell(row, 3).border = _THIN
    else:
        sheet.cell(row, 1, "Поставок пока нет")

    sheet.auto_filter.ref = None
    sheet.freeze_panes = "A3"
    sheet.print_title_rows = "1:1"
    sheet.sheet_view.showGridLines = False
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _write_shipment(sheet, row: int, view: dict) -> int:
    codes = ", ".join(box.get("box_code") or "" for box in view["boxes"]) or "—"
    when = _date_label(view.get("created_at"))
    sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
    head = sheet.cell(row, 1, f"Поставка {view.get('id') or ''} · {when}".strip())
    head.font = _WHITE
    head.fill = _BAND
    head.alignment = Alignment(vertical="center")
    for col in range(1, 5):
        sheet.cell(row, col).fill = _BAND
        sheet.cell(row, col).font = _WHITE
    sheet.row_dimensions[row].height = 22
    row += 1

    _label(sheet, row, 1, "Боксы")
    sheet.merge_cells(start_row=row, start_column=2, end_row=row, end_column=4)
    codes_cell = sheet.cell(row, 2, codes)
    codes_cell.alignment = Alignment(wrap_text=True, vertical="center")
    for col in range(1, 5):
        sheet.cell(row, col).border = _THIN
    sheet.row_dimensions[row].height = 32 if len(codes) > 40 else 18
    row += 1

    for col, text in enumerate(("Статья", "Количество", "Цена, сомони", "Сумма, сомони"), 1):
        cell = sheet.cell(row, col, text)
        cell.font = Font(bold=True, size=10, color="1F4E79")
        cell.fill = _HEAD
        cell.border = _THIN
    row += 1

    row = _line(sheet, row, "Количество мест", view["places"], view["rate_per_place"], view["places_sum"])
    row = _line(sheet, row, "Вес, кг", view["weight_kg"], view["rate_per_kg"], view["kg_sum"])
    row = _line(sheet, row, "Внутренняя доставка", None, None, view["internal_delivery"])
    for extra in view["extras"]:
        row = _line(sheet, row, f"Упаковка: {extra['title']}", None, None, extra["amount"])
    row = _line(sheet, row, "До Таджикистана", None, None, view["before_local"], bold=True)
    local = "не внесено" if view["local_pending"] else view["local_cost"]
    row = _line(sheet, row, "Оплата в Таджикистане", None, None, local, bold=True)
    row = _line(sheet, row, "Итого", None, None, view["total"], bold=True, fill=_TOTAL)
    return row


def _label(sheet, row, col, text, bold=False, fill=None):
    cell = sheet.cell(row, col, text)
    cell.font = _BOLD if bold else Font(size=11)
    cell.border = _THIN
    cell.alignment = Alignment(vertical="center")
    if fill is not None:
        cell.fill = fill
    return cell


def _line(sheet, row, title, qty, price, total, bold=False, fill=None) -> int:
    _label(sheet, row, 1, title, bold=bold, fill=fill)
    qty_cell = sheet.cell(row, 2, qty if qty is not None else "—")
    price_cell = sheet.cell(row, 3, price if price is not None else "—")
    total_cell = sheet.cell(row, 4, total)
    for cell in (qty_cell, price_cell, total_cell):
        cell.border = _THIN
        cell.alignment = Alignment(horizontal="right", vertical="center")
        cell.font = _BOLD if bold else Font(size=11)
        if fill is not None:
            cell.fill = fill
    if isinstance(qty, (int, float)):
        qty_cell.number_format = '#,##0.###'
    if isinstance(price, (int, float)):
        price_cell.number_format = '#,##0.00'
    if isinstance(total, (int, float)):
        total_cell.number_format = '#,##0.00'
    return row + 1
