"""Фразы карточек статуса на трёх языках. Без базы и сети.

Таджикские и узбекские строки собраны из тех же слов, что уже стоят в Mini App
(note_iu_stock, note_transit, note_at_pvz, note_ready, home_my_packages, addr_copy).
"""
from __future__ import annotations

from services.inbox_text import norm_lang

IU, TRANSIT, AT_PVZ, READY = "IU_STOCK", "IN_TRANSIT", "AT_PVZ", "READY_FOR_PICKUP"

_UI = {
    "ru": {
        "button": "Мои посылки",
        "copy": "копировать",
        "copied": "скопировано",
        "more": "и ещё {n}",
        "hint": "Когда закончим, пришлём уведомление о готовности",
        "your_pvz": "Ваш ПВЗ",
        "iu": "Иу, Китай",
        "china": "Китай",
        "country": "Таджикистан",
        "pvz": "ПВЗ",
    },
    "tj": {
        "button": "Бастаҳои ман",
        "copy": "нусха",
        "copied": "нусха шуд",
        "more": "ва боз {n}",
        "hint": "Вақте бастаро гирифтан мумкин шавад, огоҳӣ мефиристем",
        "your_pvz": "ПВЗ-и шумо",
        "iu": "Иу, Чин",
        "china": "Чин",
        "country": "Тоҷикистон",
        "pvz": "ПВЗ",
    },
    "uz": {
        "button": "Менинг посылкаларим",
        "copy": "нусхалаш",
        "copied": "нусхаланди",
        "more": "ва яна {n}",
        "hint": "Посылкани олиб кетиш мумкин бўлганда хабар юборамиз",
        "your_pvz": "Сизнинг ПВЗ",
        "iu": "Иу, Хитой",
        "china": "Хитой",
        "country": "Тожикистон",
        "pvz": "ПВЗ",
    },
}

# (одна посылка, несколько). {n} — число, {pvz} — пункт выдачи.
_SENTENCES = {
    "tj": {
        IU: (
            "Бастаи шумо дар анбори Чин қабул шуд",
            "{n} баста дар анбори Чин қабул шуданд",
        ),
        TRANSIT: (
            "Бастаи шумо аз анбори Чин баромад ва ба Тоҷикистон меояд",
            "{n} баста аз анбори Чин баромаданд ва ба Тоҷикистон меоянд",
        ),
        AT_PVZ: (
            "Бастаи шумо ба {pvz} расид ва ҷудо карда мешавад",
            "{n} баста ба {pvz} расиданд ва ҷудо карда мешаванд",
        ),
        READY: (
            "Бастаи шуморо дар {pvz} гирифтан мумкин аст",
            "{n} бастаро дар {pvz} гирифтан мумкин аст",
        ),
    },
    "uz": {
        IU: (
            "Посылкангиз Хитой омборида қабул қилинди",
            "{n} та посылка Хитой омборида қабул қилинди",
        ),
        TRANSIT: (
            "Посылкангиз Хитой омборидан чиқди ва Тожикистонга кетаяпти",
            "{n} та посылка Хитой омборидан чиқди ва Тожикистонга кетаяпти",
        ),
        AT_PVZ: (
            "Посылкангиз {pvz} га етиб келди ва сараланмоқда",
            "{n} та посылка {pvz} га етиб келди ва сараланмоқда",
        ),
        READY: (
            "Посылкангизни {pvz} дан олиб кетиш мумкин",
            "{n} та посылкани {pvz} дан олиб кетиш мумкин",
        ),
    },
}

# То, что стоит в карточке после крупного числа: (одна, несколько).
_AFTER_NUMBER = {
    "tj": {
        IU: ("баста дар анбори Чин қабул шуд", "баста дар анбори Чин қабул шуданд"),
        TRANSIT: (
            "баста аз анбори Чин баромад ва ба Тоҷикистон меояд",
            "баста аз анбори Чин баромаданд ва ба Тоҷикистон меоянд",
        ),
        AT_PVZ: (
            "баста ба ПВЗ расид ва ҷудо карда мешавад",
            "баста ба ПВЗ расиданд ва ҷудо карда мешаванд",
        ),
        READY: ("бастаро дар ПВЗ гирифтан мумкин аст", "бастаро дар ПВЗ гирифтан мумкин аст"),
    },
    "uz": {
        IU: ("та посылка Хитой омборида қабул қилинди",) * 2,
        TRANSIT: ("та посылка Хитой омборидан чиқди ва Тожикистонга кетаяпти",) * 2,
        AT_PVZ: ("та посылка ПВЗга етиб келди ва сараланмоқда",) * 2,
        READY: ("та посылкани ПВЗдан олиб кетиш мумкин",) * 2,
    },
}


# Карточка после выдачи. Вопрос и кнопка — те же, что в баннере Mini App
# (home_review_title, home_review_btn).
_REVIEW_UI = {
    "ru": {"question": "Как прошла выдача?", "button": "Оценить", "thanks": "Спасибо, что выбрали Drop!"},
    "tj": {"question": "Супоридан чӣ гуна буд?", "button": "Баҳо диҳед", "thanks": "Ташаккур!"},
    "uz": {"question": "Бериш қандай ўтди?", "button": "Баҳолаш", "thanks": "Раҳмат!"},
}

# (одна посылка, несколько): полная фраза и хвост после крупного числа.
_RECEIVED = {
    "tj": ("Шумо бастаро гирифтед", "Шумо {n} бастаро гирифтед"),
    "uz": ("Посылкани олиб кетдингиз", "{n} та посылкани олиб кетдингиз"),
}
_RECEIVED_AFTER_NUMBER = {
    "tj": "бастаро гирифтед",
    "uz": "та посылкани олиб кетдингиз",
}


def theme_status(status: str | None) -> str:
    code = (status or "").strip().upper()
    if code in {"AT_PVZ", "IN_STOCK"}:
        return AT_PVZ
    if code in {"READY_FOR_PICKUP", "ISSUED"}:
        return READY
    if code == "IN_TRANSIT":
        return TRANSIT
    return IU


def ui(lang: str | None) -> dict:
    return _UI[norm_lang(lang)]


def package_word(count: int) -> str:
    n = abs(int(count))
    if n % 10 == 1 and n % 100 != 11:
        return "посылка"
    if 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
        return "посылки"
    return "посылок"


def _ru_tail(status: str, one: bool, place: str, short: bool) -> str:
    """Часть русской фразы после слова «посылок». short — ПВЗ вынесен в карточке отдельно."""
    if status == TRANSIT:
        return "покинула Китай и едет к вам" if one else "покинули Китай и едут к вам"
    if status == AT_PVZ:
        where = "в ПВЗ" if short else f"в {place}" if place else "в ваш ПВЗ"
        return f"прибыла {where}, мы её сортируем" if one else f"прибыли {where}, мы их сортируем"
    if status == READY:
        where = "в ПВЗ" if short else f"в ПВЗ «{place}»" if place else "в вашем ПВЗ"
        return f"ждёт вас {where}" if one else f"ждут вас {where}"
    return "принята на нашем складе в Китае" if one else "приняты на нашем складе в Китае"


def widget_phrase(status: str | None, count: int, lang: str | None = "ru") -> str:
    """Текст карточки справа от крупного числа."""
    code = theme_status(status)
    n = max(1, int(count or 1))
    language = norm_lang(lang)
    if language == "ru":
        word = package_word(n)
        return f"{word} {_ru_tail(code, word == 'посылка', '', True)}"
    return _AFTER_NUMBER[language][code][0 if n == 1 else 1]


def status_headline(
    status: str | None,
    count: int,
    pvz: str | None = None,
    lang: str | None = "ru",
) -> str:
    """Полная фраза: обычное сообщение и подпись к карточке."""
    code = theme_status(status)
    n = max(1, int(count or 1))
    place = (pvz or "").strip()
    language = norm_lang(lang)
    if language == "ru":
        word = package_word(n)
        one = word == "посылка"
        text = f"{'Ваша' if one else 'Ваши'} {n} {word} {_ru_tail(code, one, place, False)}"
    else:
        template = _SENTENCES[language][code][0 if n == 1 else 1]
        text = template.format(n=n, pvz=place or _UI[language]["pvz"])
    if code == AT_PVZ:
        text = f"{text}. {_UI[language]['hint']}."
    return text


def review_ui(lang: str | None) -> dict:
    return _REVIEW_UI[norm_lang(lang)]


def review_phrase(count: int, lang: str | None = "ru") -> str:
    """Текст карточки «получено» справа от крупного числа."""
    n = max(1, int(count or 1))
    language = norm_lang(lang)
    if language != "ru":
        return _RECEIVED_AFTER_NUMBER[language]
    word = package_word(n)
    done = {"посылка": "получена", "посылки": "получены"}.get(word, "получено")
    return f"{word} {done}"


def review_headline(count: int, lang: str | None = "ru") -> str:
    """Полная фраза после выдачи: подпись к карточке и запасной текст."""
    n = max(1, int(count or 1))
    language = norm_lang(lang)
    words = _REVIEW_UI[language]
    if language == "ru":
        word = package_word(n)
        one = word == "посылка"
        received = f"{'Ваша' if one else 'Ваши'} {n} {word} {'получена' if one else 'получены'}"
    else:
        received = _RECEIVED[language][0 if n == 1 else 1].format(n=n)
    return f"{received}. {words['thanks']} {words['question']}"


def place_chip(status: str | None, pvz: str | None, lang: str | None = "ru") -> str:
    code = theme_status(status)
    words = ui(lang)
    place = (pvz or "").strip()
    if code == IU:
        return words["iu"]
    if code == TRANSIT:
        return f"{words['china']} → {place or words['country']}"
    return place or words["your_pvz"]
