"""Темы супергруппы → кнопка Mini App, если раздел есть; иначе только чат."""
import os
import re

BOT_USERNAME = (os.getenv("BOT_USERNAME") or "cargo365plus_bot").lstrip("@")

# Ключи startapp: латиница/цифры/_- (ограничение Telegram).
SECTIONS = (
    {
        "code": "pkg",
        "startapp": "packages",
        "path": "/packages",
        "keys": ("отследить", "посылк", "трек", "track", "parcel"),
        "picker": "📦 Отследить посылку",
        "button": "📦 Открыть посылки",
        "pin": "📦 Здесь можно отследить посылки.\n\nКнопка откроет Mini App — раздел «Посылки».",
    },
    {
        "code": "svc",
        "startapp": "services",
        "path": "/services",
        "keys": ("фото", "отчет", "отчёт", "report"),
        "picker": "📸 Фото отчёты",
        "button": "📸 Открыть фотоотчёт",
        "pin": "📸 Заявка на фото/видеоотчёт со склада.\n\nКнопка откроет Mini App — доп. услуги.",
    },
    {
        "code": "adr",
        "startapp": "address",
        "path": "/address",
        "keys": ("адрес", "склад", "warehouse", "address"),
        "picker": "📍 Адреса складов",
        "button": "📍 Открыть адреса",
        "pin": "📍 Адреса складов для заказов из Китая.\n\nКнопка откроет Mini App — адреса.",
    },
    {
        "code": "none",
        "startapp": None,
        "path": None,
        "keys": (
            "поддержк", "вопрос", "чат",
            "тариф", "оплат",
            "новост", "объявлен",
        ),
        "picker": None,  # в пикере отдельные пункты без Mini App
        "button": None,
        "pin": None,
    },
)

CHAT_ONLY = (
    {
        "code": "sup",
        "keys": ("поддержк", "вопрос", "чат"),
        "picker": "💬 Вопросы / поддержка",
        "pin": "💬 Пишите вопросы сюда — ответим в этом чате.",
    },
    {
        "code": "pay",
        "keys": ("тариф", "оплат"),
        "picker": "💳 Тарифы и оплата",
        "pin": "💳 Тарифы и оплата — пишите в эту тему.",
    },
    {
        "code": "news",
        "keys": ("новост", "объявлен"),
        "picker": "📢 Новости и объявления",
        "pin": "📢 Новости и объявления Drop — читайте и пишите здесь.",
    },
)

_NORM = re.compile(r"\s+")


def mini_app_url(startapp: str) -> str:
    return f"https://t.me/{BOT_USERNAME}?startapp={startapp}"


def _norm(text: str) -> str:
    return _NORM.sub(" ", (text or "").strip().lower())


def match_section(title: str):
    """Возвращает (kind, item): kind = 'app' | 'chat' | None."""
    t = _norm(title)
    if not t:
        return None, None
    for item in SECTIONS:
        if item["code"] == "none":
            continue
        if any(k in t for k in item["keys"]):
            return "app", item
    for item in CHAT_ONLY:
        if any(k in t for k in item["keys"]):
            return "chat", item
    return None, None


def section_by_code(code: str):
    if code == "none" or code in {c["code"] for c in CHAT_ONLY}:
        for item in CHAT_ONLY:
            if item["code"] == code:
                return "chat", item
        return "chat", CHAT_ONLY[0]
    for item in SECTIONS:
        if item["code"] == code:
            return "app", item
    return None, None
