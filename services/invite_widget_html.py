"""Вёрстка карточки «пригласи друга». Без базы и сети."""
from __future__ import annotations

import html as html_lib

from services.invite_widget_text import invite_ui
from services.parcel_widget_html import BASE_CSS, JS_SCENE, SPARK_CSS, paint

ACCENT = ("#D6FF4A", "214,255,74")

# Два круга (ты и друг) соединяются дугой, между ними вспыхивает «5%».
_SCENE_HTML = (
    '<div class="a"></div><div class="a b"></div><div class="arc"></div>'
    '<div class="g">5%</div>'
    '<div class="sp"></div><div class="sp sq"></div><div class="sp sr"></div><div class="sp ss"></div>'
    '<div class="fl"></div>'
)
_SCENE_CSS = (
    ".a{position:absolute;left:18%;bottom:36px;width:44px;height:44px;border-radius:22px;"
    "background:#F6F3FB;box-shadow:0 0 0 3px #241E30}"
    ".a::after{content:\"\";position:absolute;left:12px;top:14px;width:20px;height:12px;"
    "border-radius:10px 10px 4px 4px;background:#241E30}"
    ".a::before{content:\"\";position:absolute;left:15px;top:8px;width:14px;height:14px;"
    "border-radius:8px;background:#241E30}"
    ".b{left:auto;right:18%;background:@A}"
    ".b::before,.b::after{background:#16131C}"
    ".arc{position:absolute;left:28%;right:28%;bottom:54px;height:36px;border:2px solid @A;"
    "border-bottom:0;border-radius:40px 40px 0 0;opacity:.85}"
    ".g{position:absolute;left:50%;bottom:68px;margin-left:-22px;width:44px;height:28px;"
    "border-radius:10px;background:@A;color:#16131C;font-size:.78em;font-weight:800;"
    "line-height:28px;text-align:center;letter-spacing:-.02em}"
    ".go .g{animation:pop .55s both}"
    "@keyframes pop{0%{transform:scale(0)}70%{transform:scale(1.2)}100%{transform:none}}"
    ".go .arc{animation:arc .7s both}"
    "@keyframes arc{from{opacity:0;transform:scaleX(.4)}to{opacity:.85;transform:none}}"
)

_BODY_CSS = (
    ".u{margin:8px 16px 0;font-size:.88em;line-height:1.35;color:#A79FB4}"
    ".perk{margin:8px 16px 0;padding:10px 12px;border-radius:14px;background:#1C1828;"
    "font-size:.86em;font-weight:600;line-height:1.35;color:#F6F3FB}"
    ".note{margin:8px 16px 0;font-size:.78em;line-height:1.35;color:#6E6680}"
)

_JS = (
    "var W=window.TelegramWidget,D=document,g=function(i){return D.getElementById(i)},"
    "s=g('s'),F=requestAnimationFrame;"
    "function H(t){try{W.HapticFeedback.impactOccurred(t||'light')}catch(e){}}"
    "g('o').onclick=function(){W.openTelegramLink('@U')};"
) + JS_SCENE


def invite_html(share_url: str = "", lang: str | None = "ru") -> str:
    """share_url — https://t.me/share/url?... с персональной ref-ссылкой."""
    words = invite_ui(lang)
    accent, rgb = ACCENT
    esc = html_lib.escape
    # В JS-строке одинарные кавычки: URL не должен их содержать.
    safe_url = share_url.replace("\\", "").replace("'", "")
    script = paint(_JS, accent, rgb).replace("@U", safe_url)
    css = paint(BASE_CSS + _SCENE_CSS + SPARK_CSS + _BODY_CSS, accent, rgb)
    return (
        "<body>"
        f'<div class="s go" id="s">{_SCENE_HTML}</div>'
        f'<div class="h" id="h"><b id="n">{esc(words["badge"])}</b>'
        f'<p>{esc(words["title"])}</p></div>'
        f'<p class="u">{esc(words["lead"])}</p>'
        f'<div class="perk">{esc(words["perk"])}</div>'
        f'<p class="note">{esc(words["note"])}</p>'
        f'<div class="c">{esc(words["chip"])}</div>'
        f'<button id="o" type="button">{esc(words["button"])}</button>'
        f"<style>{css}</style>"
        f"<script>{script}</script>"
        "</body>"
    )
