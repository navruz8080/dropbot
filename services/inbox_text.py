"""Тексты пинга в бот и правило, когда его слать. Без базы и Telegram."""

STATUS_KIND = {
    "IU_STOCK": "iu_stock",
    "IN_TRANSIT": "transit",
    "AT_PVZ": "at_pvz",
    "READY_FOR_PICKUP": "ready",
    "PROBLEM": "problem",
}

OPEN_LABEL = {
    "ru": "Открыть уведомления",
    "tj": "Кушодани огоҳиҳо",
    "uz": "Хабарларни очиш",
}


def norm_lang(lang: str | None) -> str:
    code = (lang or "ru").strip().lower()
    if code == "tg":
        code = "tj"
    if code not in ("ru", "tj", "uz"):
        return "ru"
    return code


def should_ping(unread_before: int, wave_has_ready: bool) -> bool:
    """Пока прошлые не прочитаны, в чат не пишем ещё раз.

    «Можно забирать» — исключение: об этом пишем всегда.
    """
    if wave_has_ready:
        return True
    return int(unread_before or 0) <= 0


def _ru_plural(n: int) -> str:
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return "one"
    if 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
        return "few"
    return "many"


def bot_message(lang: str | None, unread: int, ready_count: int = 0) -> str:
    code = norm_lang(lang)
    ready = int(ready_count or 0)
    pending = max(int(unread or 0), 1)
    if ready > 0:
        return _ready_line(code, ready)
    return _digest_line(code, pending)


def _ready_line(lang: str, n: int) -> str:
    if lang == "tj":
        if n == 1:
            return "Бастаи шумо дар ПВЗ интизор аст."
        return f"{n} баста дар ПВЗ интизоранд."
    if lang == "uz":
        if n == 1:
            return "1 та посылкангиз ПВЗда кутяпти."
        return f"{n} та посылкангиз ПВЗда кутяпти."
    form = _ru_plural(n)
    if form == "one":
        if n == 1:
            return "Ваша 1 посылка ждёт в ПВЗ."
        return f"Ваша {n} посылка ждёт в ПВЗ."
    if form == "few":
        return f"Ваши {n} посылки ждут в ПВЗ."
    return f"Ваши {n} посылок ждут в ПВЗ."


def _digest_line(lang: str, n: int) -> str:
    if lang == "tj":
        if n == 1:
            return "Шумо 1 огоҳӣ доред. Онро дар барнома хонед."
        return f"Шумо {n} огоҳӣ доред. Онҳоро дар барнома хонед."
    if lang == "uz":
        if n == 1:
            return "Сизда 1 та хабар бор. Уни иловада ўқинг."
        return f"Сизда {n} та хабар бор. Уларни иловада ўқинг."
    form = _ru_plural(n)
    if form == "one":
        if n == 1:
            return "У вас 1 уведомление. Прочитайте его в приложении."
        return f"У вас {n} уведомление. Прочитайте его в приложении."
    if form == "few":
        return f"У вас {n} уведомления. Прочитайте их в приложении."
    return f"У вас {n} уведомлений. Прочитайте их в приложении."
