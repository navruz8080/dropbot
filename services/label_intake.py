"""
Пакетная приёмка этикеток Иу: штрихкод (трек) + локальный OCR (код / телефон).

Без платных API. Зависимости: pyzxing, pytesseract, OpenCV, Pillow, Tesseract OCR.
На китайских этикетках код клиента обычно рядом с адресом склада:
  SP1 M8BLZ/Ahmedova   KH1 B76TH 000206174   SP1 2U7D2
"""
from __future__ import annotations

import asyncio
import os
import re
import tempfile
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

import cv2
import numpy as np
from sqlalchemy import text as sql_text

from database.db import async_session
from services.user_code import (
    ALPHABET,
    looks_like_user_code,
    normalize_user_code_for_lookup,
)

_TESS_CANDIDATES = [
    os.environ.get("TESSERACT_CMD") or "",
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]

MEDIA_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "media",
    "iu_intake",
)

# KH1 XXXXX / SP1 XXXXX / NP0 XXXXX — допускаем склейку и хвост /Имя или цифры
_CODE_FLEX_RE = re.compile(
    r"(?<![A-Z0-9])"
    r"((?:KH|SP|NP)\s*[0-9OIl]?\s*[A-Z0-9]{4,6})"
    r"(?![A-Z0-9]{3,})",
    re.IGNORECASE,
)
_OLD_FIVE_RE = re.compile(rf"(?<![A-Z0-9])([{ALPHABET}]{{5}})(?![A-Z0-9])")
_PHONE_CHUNK_RE = re.compile(r"(?:\+?\d[\d\s\-()]{7,}\d)")
_TRACK_DIGITS_RE = re.compile(r"(?<!\d)(\d{12,15})(?!\d)")
_FALSE_FIVE = {
    "TRACK", "STOCK", "BOXES", "PHONE", "LABEL", "CARGO", "ADMIN",
    "START", "CHECK", "PACKS", "ORDER", "SPACE", "PLACE", "CHINA",
    "EXPRESS", "YIWU",
}

# Типичные путаницы OCR на складских этикетках
_OCR_CONFUSIONS: dict[str, str] = {
    "B": "8", "8": "B",
    "S": "5", "5": "S",
    "Z": "2", "2": "Z",
    "G": "6", "6": "G",
    "E": "2",  # 2U7DE → 2U7D2
    "Q": "O",  # редко, отфильтруется алфавитом
}

_code_cache: Optional[list[tuple]] = None  # (compact, row)


@dataclass
class IntakeResult:
    photo_path: str
    track: Optional[str] = None
    user_id: Optional[int] = None
    user_label: Optional[str] = None
    user_code: Optional[str] = None
    phone_hit: Optional[str] = None
    confidence: str = "low"  # high | low
    reason: str = ""
    ocr_codes: list[str] = field(default_factory=list)
    ocr_phones: list[str] = field(default_factory=list)
    ocr_raw: str = ""
    existing_package_id: Optional[int] = None
    existing_status: Optional[str] = None
    existing_user_id: Optional[int] = None
    action: str = "create"  # create | promote_awaiting | duplicate | skip


def intake_day_dir(day: Optional[date] = None) -> str:
    d = day or date.today()
    path = os.path.join(MEDIA_ROOT, d.isoformat())
    os.makedirs(path, exist_ok=True)
    return path


def _configure_tesseract() -> bool:
    try:
        import pytesseract
    except ImportError:
        return False
    for cand in _TESS_CANDIDATES:
        if cand and os.path.isfile(cand):
            pytesseract.pytesseract.tesseract_cmd = cand
            return True
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _load_bgr(path: str) -> Optional[np.ndarray]:
    data = np.fromfile(path, dtype=np.uint8)
    if data.size == 0:
        return None
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    return img


def _imwrite_temp(img: np.ndarray, suffix: str = ".jpg") -> str:
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
    if not ok:
        raise RuntimeError("imencode failed")
    fd, tmp = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    with open(tmp, "wb") as f:
        f.write(buf.tobytes())
    return tmp


def _preprocess_variants(bgr: np.ndarray) -> list[np.ndarray]:
    """Компактный набор предобработок (скорость + читаемость мелкого текста)."""
    h, w = bgr.shape[:2]
    scale = 2.2 if max(h, w) < 1800 else (1.6 if max(h, w) < 2600 else 1.2)
    bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    eq = clahe.apply(gray)

    thr = cv2.adaptiveThreshold(
        eq, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 35, 12
    )
    # Чуть утолщаем штрихи букв
    kernel = np.ones((2, 2), np.uint8)
    thr_d = cv2.dilate(thr, kernel, iterations=1)

    return [eq, thr, thr_d]


def decode_barcode(path: str) -> Optional[str]:
    """Штрихкод / QR — оригинал, повороты, предобработка."""
    try:
        from pyzxing import BarCodeReader

        reader = BarCodeReader()
        candidates: list[str] = []

        def _collect(result) -> None:
            if not result:
                return
            for item in result:
                data = item.get("parsed") or item.get("raw")
                if data is None:
                    continue
                if isinstance(data, bytes):
                    data = data.decode("utf-8", errors="ignore")
                text = str(data).strip()
                if text:
                    candidates.append(text)

        def _best() -> Optional[str]:
            digitish = [c for c in candidates if re.fullmatch(r"\d{12,20}", c)]
            if digitish:
                return max(digitish, key=len)
            return None

        _collect(reader.decode(path))
        if _best():
            return _best()

        bgr = _load_bgr(path)
        tmp_paths: list[str] = []
        try:
            if bgr is not None:
                rotations = [bgr]
                rotations.append(cv2.rotate(bgr, cv2.ROTATE_90_CLOCKWISE))
                rotations.append(cv2.rotate(bgr, cv2.ROTATE_180))
                for base in rotations:
                    for var in [cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)] + _preprocess_variants(base)[:1]:
                        var3 = cv2.cvtColor(var, cv2.COLOR_GRAY2BGR) if len(var.shape) == 2 else var
                        tmp = _imwrite_temp(var3)
                        tmp_paths.append(tmp)
                        try:
                            _collect(reader.decode(tmp))
                        except Exception:
                            pass
                        if _best():
                            return _best()
        finally:
            for t in tmp_paths:
                try:
                    os.remove(t)
                except OSError:
                    pass

        digitish = [c for c in candidates if re.fullmatch(r"\d{10,20}", c)]
        if digitish:
            return max(digitish, key=len)
        if candidates:
            longish = [c for c in candidates if len(c) >= 10]
            return max(longish or candidates, key=len)
        return None
    except Exception as e:
        print(f"[label_intake] barcode error: {e}")
        return None


def _ocr_one(img: np.ndarray, config: str, lang: str = "eng") -> str:
    import pytesseract

    try:
        return pytesseract.image_to_string(img, lang=lang, config=config) or ""
    except Exception:
        return ""


def _text_has_code(text: str) -> bool:
    return bool(extract_candidates(text).get("user_codes"))


def ocr_text(path: str) -> str:
    """
    OCR с ранним выходом: как только нашли KH1/SP1 — останавливаемся.
    """
    if not _configure_tesseract():
        return ""
    try:
        bgr = _load_bgr(path)
        if bgr is None:
            from PIL import Image, ImageOps, ImageEnhance
            import pytesseract

            img = ImageOps.exif_transpose(Image.open(path))
            gray = ImageEnhance.Contrast(ImageOps.grayscale(img)).enhance(1.8)
            return pytesseract.image_to_string(gray, lang="eng", config="--oem 3 --psm 6") or ""

        chunks: list[str] = []
        variants = _preprocess_variants(bgr)
        whitelist = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789abcdefghjklmnpqrstuvwxyz /-"

        # 1) Сначала whitelist-проходы (лучше ловят SP1/KH1 среди китайского)
        for var in variants:
            for psm in (6, 11):
                cfg = f"--oem 3 --psm {psm} -c tessedit_char_whitelist={whitelist}"
                t = _ocr_one(var, cfg)
                if t.strip():
                    chunks.append(t)
                    if _text_has_code("\n".join(chunks)):
                        return "\n".join(chunks)

        # 2) Общий eng без whitelist
        for var in variants[:2]:
            for psm in (6, 4):
                t = _ocr_one(var, f"--oem 3 --psm {psm}")
                if t.strip():
                    chunks.append(t)
                    if _text_has_code("\n".join(chunks)):
                        return "\n".join(chunks)

        return "\n".join(chunks)
    except Exception as e:
        print(f"[label_intake] ocr error: {e}")
        return ""


def _ocr_fix_prefix_noise(s: str) -> str:
    """Частые OCR-ошибки префикса: SPI→SP1, KHl→KH1, SPl→SP1."""
    s = s.upper()
    s = s.replace("SPI", "SP1").replace("SPL", "SP1").replace("SPO", "SP0")
    s = s.replace("KHI", "KH1").replace("KHL", "KH1").replace("KHO", "KH0")
    s = s.replace("NPI", "NP1").replace("NPO", "NP0")
    # O/0 в позиции цифры префикса: SPО → SP0 уже частично
    s = re.sub(r"\b(KH|SP|NP)[O]\b", r"\g<1>0", s)
    s = re.sub(r"\b(KH|SP|NP)[Il|]\b", r"\g<1>1", s)
    return s


def _normalize_found_code(raw: str) -> Optional[str]:
    """Приводит найденный кусок к виду KH1XXXXX / SP1XXXXX."""
    s = _ocr_fix_prefix_noise(raw)
    s = re.sub(r"[^A-Z0-9]", "", s)
    # Ожидаем PREFIX + digit? + 5 chars
    m = re.match(r"^(KH|SP|NP)([0-9]?)([A-Z0-9]{4,6})$", s)
    if not m:
        return None
    pref, digit, rest = m.group(1), m.group(2), m.group(3)
    if not digit:
        # SP M8BLZ → часто потеряна 1; если rest 5 символов — подставим 1 для KH/SP
        if pref in ("KH", "SP") and len(rest) == 5:
            digit = "1"
        elif pref == "NP" and len(rest) == 5:
            digit = "0"
        else:
            return None
    # Если rest 6 символов и начинается с цифры — это digit+5
    if len(rest) == 6 and rest[0].isdigit():
        digit, rest = rest[0], rest[1:]
    if len(rest) != 5:
        # обрежем/паддинг не делаем — только точные 5
        if len(rest) > 5:
            rest = rest[:5]
        else:
            return None
    # Суффикс должен быть из алфавита склада
    if not all(c in ALPHABET for c in rest):
        # смягчение: разрешаем 0/1/O/I которые уже убраны из ALPHABET — попробуем заменить
        fixed = []
        for c in rest:
            if c in ALPHABET:
                fixed.append(c)
            elif c == "0":
                fixed.append("O")  # нет O в alphabet — skip
                return None
            elif c == "1":
                return None
            elif c == "I":
                return None
            else:
                return None
        rest = "".join(fixed)
    code = f"{pref}{digit}{rest}"
    if looks_like_user_code(code):
        # Красивый вид с пробелом
        return f"{pref}{digit} {rest}"
    return None


def extract_candidates(text: str) -> dict[str, list[str]]:
    """Из OCR-текста: кандидаты user_code и телефоны (last 9)."""
    raw = text or ""
    upper = _ocr_fix_prefix_noise(raw.upper())
    # Упростим: слэш после кода часто имя — заменим на пробел для regex
    upper_flat = upper.replace("/", " ")

    codes: list[str] = []
    seen_c: set[str] = set()

    for m in _CODE_FLEX_RE.finditer(upper_flat):
        norm = _normalize_found_code(m.group(1))
        if not norm:
            continue
        key = normalize_user_code_for_lookup(norm)
        if key not in seen_c:
            seen_c.add(key)
            codes.append(norm)

    # Склейка без пробелов: SP1M8BLZ, KH1B76TH
    for m in re.finditer(r"(KH|SP|NP)[0-9OIl]?[A-Z0-9]{5}", upper_flat):
        norm = _normalize_found_code(m.group(0))
        if not norm:
            continue
        key = normalize_user_code_for_lookup(norm)
        if key not in seen_c:
            seen_c.add(key)
            codes.append(norm)

    if not codes:
        for m in _OLD_FIVE_RE.finditer(upper_flat):
            five = m.group(1)
            if five in _FALSE_FIVE:
                continue
            if five not in seen_c and looks_like_user_code(five):
                seen_c.add(five)
                codes.append(five)

    phones: list[str] = []
    seen_p: set[str] = set()

    def _add_phone(digits: str, prefer: bool = False) -> None:
        digits = "".join(c for c in digits if c.isdigit())
        if len(digits) < 9:
            return
        if len(digits) >= 13:
            return
        last9 = digits[-9:]
        if last9 not in seen_p:
            seen_p.add(last9)
            phones.append(last9)

    for m in _PHONE_CHUNK_RE.finditer(raw):
        chunk = m.group(0)
        digs = "".join(c for c in chunk if c.isdigit())
        prefer = chunk.strip().startswith("+") or 9 <= len(digs) <= 12
        _add_phone(chunk, prefer=prefer)

    spaced = "".join(c if c.isdigit() or c.isspace() else " " for c in raw)
    for m in re.finditer(r"(?<!\d)\d{9,12}(?!\d)", spaced):
        _add_phone(m.group(0), prefer=True)

    # Китайский «转» extension: 17283428168转6946 — берём основную часть до 转
    for m in re.finditer(r"(\d{11})\s*转", raw):
        _add_phone(m.group(1), prefer=True)

    tracks = [m.group(1) for m in _TRACK_DIGITS_RE.finditer(re.sub(r"\s+", "", raw))]

    return {"user_codes": codes, "phones_last9": phones, "tracks": tracks}


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    if abs(len(a) - len(b)) > 2:
        return 99
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            ins = cur[j - 1] + 1
            delete = prev[j] + 1
            sub = prev[j - 1] + (ca != cb)
            cur.append(min(ins, delete, sub))
        prev = cur
    return prev[-1]


def _confusion_variants(compact: str) -> list[str]:
    """Исходный код + варианты с 1 заменой по таблице OCR-путаниц."""
    compact = compact.upper()
    out = {compact}
    for i, ch in enumerate(compact):
        alt = _OCR_CONFUSIONS.get(ch)
        if not alt:
            continue
        out.add(compact[:i] + alt + compact[i + 1 :])
    return list(out)


def _expand_code_candidates(codes: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for c in codes:
        for v in _confusion_variants(normalize_user_code_for_lookup(c)):
            if not looks_like_user_code(v):
                # вернём пробел для префиксных
                m = re.match(r"^((?:KH|SP|NP)\d)([A-Z0-9]{5})$", v)
                if not m:
                    continue
                pretty = f"{m.group(1)} {m.group(2)}"
            else:
                pretty = c if normalize_user_code_for_lookup(c) == v else v
                if re.match(r"^(?:KH|SP|NP)\d[A-Z0-9]{5}$", v):
                    pretty = f"{v[:3]} {v[3:]}"
            key = normalize_user_code_for_lookup(pretty)
            if key not in seen and (looks_like_user_code(pretty) or looks_like_user_code(key)):
                seen.add(key)
                out.append(pretty if " " in pretty or len(key) == 5 else f"{key[:3]} {key[3:]}")
    return out


async def _load_code_index() -> list[tuple]:
    """Кэш всех user_code: (compact, row)."""
    global _code_cache
    if _code_cache is not None:
        return _code_cache
    async with async_session() as session:
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, pvz_id, user_code
                FROM users
                WHERE user_code IS NOT NULL AND TRIM(user_code) <> ''
                """
            )
        )
        rows = list(r.fetchall())
    _code_cache = [
        (normalize_user_code_for_lookup(str(row[4])), row)
        for row in rows
        if row[4]
    ]
    return _code_cache


def clear_code_cache() -> None:
    global _code_cache
    _code_cache = None


async def _fuzzy_codes_from_ocr_blob(ocr_text_val: str) -> list[str]:
    """
    Ищет коды клиентов прямо в «каше» OCR сравнением с БД (расстояние ≤ 1).
    Это ловит SP1MBBLZ ≈ SP1M8BLZ и SP12U7DE ≈ SP12U7D2.
    """
    blob = re.sub(r"[^A-Z0-9]", "", _ocr_fix_prefix_noise((ocr_text_val or "").upper()))
    if len(blob) < 7:
        return []
    index = await _load_code_index()
    found: list[str] = []
    seen: set[str] = set()
    for compact, row in index:
        if len(compact) < 7:
            # старые 5-символьные — ищем точное вхождение
            if compact in blob and compact not in seen:
                seen.add(compact)
                found.append(str(row[4]))
            continue
        if compact in blob:
            if compact not in seen:
                seen.add(compact)
                found.append(str(row[4]))
            continue
        n = len(compact)
        # Сначала точное / расстояние 1, потом при необходимости 2 (только уникальный hit)
        hit_d1 = False
        for i in range(0, max(1, len(blob) - n + 1)):
            window = blob[i : i + n]
            d = _levenshtein(window, compact)
            if d <= 1:
                if compact not in seen:
                    seen.add(compact)
                    found.append(str(row[4]))
                hit_d1 = True
                break
        if hit_d1:
            continue
    # Второй проход: расстояние 2 — только если окно похоже на тот же префикс KH1/SP1
    for compact, row in index:
        if compact in seen or len(compact) < 7:
            continue
        n = len(compact)
        prefix = compact[:3]
        if prefix not in blob and prefix[:2] not in blob:
            continue
        for i in range(0, max(1, len(blob) - n + 1)):
            window = blob[i : i + n]
            if _levenshtein(window, compact) == 2:
                if compact not in seen:
                    seen.add(compact)
                    found.append(str(row[4]))
                break
    return found


async def _users_by_code(code: str) -> list[Any]:
    nc = normalize_user_code_for_lookup(code)
    async with async_session() as session:
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, pvz_id, user_code
                FROM users
                WHERE REPLACE(UPPER(COALESCE(user_code, '')), ' ', '') = :nc
                """
            ),
            {"nc": nc},
        )
        return list(r.fetchall())


async def _users_by_phone_last9(last9: str) -> list[Any]:
    digits = "".join(c for c in (last9 or "") if c.isdigit())
    if len(digits) < 9:
        return []
    last9 = digits[-9:]
    async with async_session() as session:
        r = await session.execute(
            sql_text(
                """
                SELECT user_id, full_name, phone, pvz_id, user_code
                FROM users
                WHERE regexp_replace(COALESCE(phone, ''), '[^0-9]', '', 'g') LIKE :p
                LIMIT 10
                """
            ),
            {"p": f"%{last9}"},
        )
        return list(r.fetchall())


async def _package_by_track(track: str) -> Optional[tuple]:
    async with async_session() as session:
        r = await session.execute(
            sql_text(
                """
                SELECT id, user_id, status
                FROM packages
                WHERE track_number = :t
                LIMIT 1
                """
            ),
            {"t": track},
        )
        return r.first()


def _row_label(row) -> str:
    name = row[1] or f"ID {row[0]}"
    code = row[4] or ""
    phone = row[2] or ""
    if code:
        return f"{code} · {name}"
    return f"{name} · {phone}"


async def resolve_user(
    codes: list[str],
    phones_last9: list[str],
    ocr_raw: str = "",
) -> tuple[Optional[int], Optional[Any], str, str]:
    """
    Возвращает (user_id, row, match_via, reason).
    match_via: code | phone | conflict | none
    """
    # Варианты с OCR-путаницей B↔8, 2↔E и т.д.
    expanded = _expand_code_candidates(list(codes))
    # Прямой поиск «каши» OCR по всем кодам БД (расстояние ≤ 1)
    if ocr_raw:
        for fc in await _fuzzy_codes_from_ocr_blob(ocr_raw):
            if fc not in expanded:
                expanded.append(fc)

    code_hits: dict[int, Any] = {}
    matched_code: Optional[str] = None
    for c in expanded:
        rows = await _users_by_code(c)
        if len(rows) == 1:
            code_hits[int(rows[0][0])] = rows[0]
            matched_code = str(rows[0][4] or c)
        elif len(rows) > 1:
            return None, None, "none", f"Код {c}: несколько пользователей"

    phone_hits: dict[int, Any] = {}
    matched_phone: Optional[str] = None
    for p in phones_last9:
        rows = await _users_by_phone_last9(p)
        if len(rows) == 1:
            phone_hits[int(rows[0][0])] = rows[0]
            matched_phone = p
        elif len(rows) > 1:
            continue

    if code_hits and phone_hits:
        common = set(code_hits) & set(phone_hits)
        if len(common) == 1:
            uid = next(iter(common))
            return uid, code_hits[uid], "code", "Код и телефон совпали"
        if set(code_hits) != set(phone_hits) and not common:
            if len(code_hits) == 1:
                uid = next(iter(code_hits))
                return uid, code_hits[uid], "code", f"Код {matched_code} (телефон спорный)"

    if len(code_hits) == 1:
        uid = next(iter(code_hits))
        return uid, code_hits[uid], "code", f"Код {matched_code}"

    if len(code_hits) > 1:
        return None, None, "none", "Несколько разных кодов на этикетке"

    if len(phone_hits) == 1:
        uid = next(iter(phone_hits))
        return uid, phone_hits[uid], "phone", f"Телефон …{matched_phone}"

    if len(phone_hits) > 1:
        return None, None, "none", "Несколько телефонов на этикетке"

    return None, None, "none", "Пользователь не найден по коду/телефону"


def _pick_track(barcode: Optional[str], ocr_tracks: list[str]) -> Optional[str]:
    digit_ocr = [t for t in ocr_tracks if re.fullmatch(r"\d{12,15}", t)]
    # Отбрасываем короткие ложные штрихкоды (типа 07136474)
    if barcode and re.fullmatch(r"\d{12,20}", barcode):
        return barcode
    if digit_ocr:
        return max(digit_ocr, key=len)
    if barcode and re.fullmatch(r"\d{10,20}", barcode):
        return barcode
    if barcode and len(barcode) >= 10:
        return barcode
    return None


async def process_photo(path: str) -> IntakeResult:
    """Один файл → IntakeResult с confidence high/low."""
    result = IntakeResult(photo_path=path)

    # OCR и штрихкод блокируют поток. В отдельном потоке бот продолжает читать сообщения.
    track_bc, text = await asyncio.gather(
        asyncio.to_thread(decode_barcode, path),
        asyncio.to_thread(ocr_text, path),
    )
    result.ocr_raw = (text or "")[:1500]
    cands = extract_candidates(text)
    result.ocr_codes = cands["user_codes"]
    result.ocr_phones = cands["phones_last9"]

    result.track = _pick_track(track_bc, cands.get("tracks") or [])

    if not result.track or len(result.track) < 3:
        result.confidence = "low"
        result.reason = "Трек не распознан (ни штрихкод, ни цифры OCR)"
        result.action = "skip"
        # Даже без трека покажем коды в review
        if result.ocr_codes or result.ocr_phones or text:
            uid, row, via, reason = await resolve_user(
                result.ocr_codes, result.ocr_phones, ocr_raw=text
            )
            result.reason = f"{result.reason}; {reason}"
            if uid and row:
                result.user_id = int(uid)
                result.user_label = _row_label(row)
                result.user_code = row[4]
                if row[4] and str(row[4]) not in result.ocr_codes:
                    result.ocr_codes = [str(row[4])] + list(result.ocr_codes)
        return result

    pkg = await _package_by_track(result.track)
    if pkg:
        result.existing_package_id = int(pkg[0])
        result.existing_user_id = int(pkg[1]) if pkg[1] else None
        result.existing_status = (pkg[2] or "").strip().upper()

    uid, row, via, reason = await resolve_user(
        result.ocr_codes, result.ocr_phones, ocr_raw=text
    )
    result.reason = reason

    if uid and row:
        result.user_id = int(uid)
        result.user_label = _row_label(row)
        result.user_code = row[4]
        if row[4] and str(row[4]) not in result.ocr_codes:
            result.ocr_codes = [str(row[4])] + list(result.ocr_codes)
        if via == "phone" and result.ocr_phones:
            result.phone_hit = result.ocr_phones[0]

    if pkg:
        st = result.existing_status or ""
        if st == "AWAITING_IU" and result.user_id and result.existing_user_id == result.user_id:
            result.action = "promote_awaiting"
            result.confidence = "high"
            result.reason = f"{reason}; трек уже AWAITING_IU → IU_STOCK"
            return result
        if st == "AWAITING_IU" and not result.user_id:
            result.user_id = result.existing_user_id
            result.action = "promote_awaiting"
            result.confidence = "low"
            result.reason = "Трек AWAITING_IU, владелец из БД; код/телефон с фото не подтверждён"
            return result
        result.action = "duplicate"
        result.confidence = "low"
        result.reason = f"Дубликат трека (status={st}, user={result.existing_user_id})"
        return result

    if result.user_id and via in ("code", "phone"):
        if row and not row[3]:
            result.confidence = "low"
            result.reason = f"{reason}; у пользователя не указан ПВЗ"
            result.action = "create"
            return result
        result.confidence = "high"
        result.action = "create"
        return result

    result.confidence = "low"
    result.action = "create" if result.track else "skip"
    if not result.user_id:
        result.reason = reason or "Нужна ручная привязка"
    return result


async def process_batch(paths: list[str]) -> list[IntakeResult]:
    clear_code_cache()
    out: list[IntakeResult] = []
    for p in paths:
        try:
            out.append(await process_photo(p))
        except Exception as e:
            r = IntakeResult(photo_path=p, confidence="low", reason=f"Ошибка: {e}", action="skip")
            out.append(r)
    return out
