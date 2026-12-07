"""Тексты карточки соцсетей и чата ПВЗ. Без базы и сети."""
from __future__ import annotations

from services.inbox_text import norm_lang

_UI = {
    "ru": {
        "badge": "Drop",
        "title": "подпишитесь на нас",
        "lead": "Подпишитесь на Drop: Тикток, инстаграм и сайт.",
        "tiktok": "TikTok",
        "instagram": "Instagram",
        "site": "Сайт",
        "support": "Написать в ПВЗ",
        "chip": "Соцсети и ПВЗ",
    },
    "tj": {
        "badge": "Drop",
        "title": "обуна шавед",
        "lead": "Ба Drop обуна шавед: Тикток, инстаграм ва сомона.",
        "tiktok": "TikTok",
        "instagram": "Instagram",
        "site": "Сомона",
        "support": "Ба ПВЗ навиштан",
        "chip": "Шабакаҳо ва ПВЗ",
    },
    "uz": {
        "badge": "Drop",
        "title": "обуна бўлинг",
        "lead": "Dropга обуна бўлинг: Тикток, инстаграм ва сайт.",
        "tiktok": "TikTok",
        "instagram": "Instagram",
        "site": "Сайт",
        "support": "ПВЗга ёзиш",
        "chip": "Тармоқлар ва ПВЗ",
    },
}


def links_ui(lang: str | None) -> dict:
    return _UI[norm_lang(lang)]


def links_caption(lang: str | None = "ru") -> str:
    words = links_ui(lang)
    return f"{words['badge']}: {words['lead']}"
