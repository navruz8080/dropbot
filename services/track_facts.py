"""Имя, вес и дата приёмки на складе для строки трека в уведомлении."""
from datetime import datetime

WAREHOUSE_STATUSES = {"IU_STOCK", "IN_STOCK"}


def accepted_moment(status: str, history_at, updated_at):
    """Дата приёмки: первая запись IU_STOCK в истории, иначе updated_at пока посылка ещё на складе."""
    if history_at is not None:
        return history_at
    code = str(status or "").strip().upper()
    if code in WAREHOUSE_STATUSES:
        return updated_at
    return None


def merge_track(raw: dict, facts: dict | None) -> dict:
    track = dict(raw or {})
    if not facts:
        return track
    for key in ("track", "name", "label", "status", "pvz", "accepted_at", "weight"):
        value = facts.get(key)
        if value in (None, "", []):
            continue
        track[key] = value
    return track


def facts_from_row(row) -> dict:
    status = str(getattr(row, "status", "") or "").strip().upper()
    name = str(getattr(row, "custom_label", "") or "").strip() or str(
        getattr(row, "description", "") or ""
    ).strip()
    accepted = accepted_moment(status, getattr(row, "accepted_at", None), getattr(row, "updated_at", None))
    weight = _weight(getattr(row, "weight", None))
    moment = _iso(accepted)
    return {
        "track": str(getattr(row, "track_number", "") or ""),
        "name": name,
        "label": name,
        "status": status,
        "weight": weight,
        "pvz": str(getattr(row, "pvz_name", "") or "").strip(),
        "accepted_at": moment,
    }


def _weight(value):
    try:
        if value is None:
            return None
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    return round(number, 2)


def _iso(value):
    if not isinstance(value, datetime):
        return None
    return value.isoformat()
