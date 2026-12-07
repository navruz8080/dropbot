"""Вёрстка карточки соцсетей. Без базы и сети.

Один ряд значков, без подписей на кнопках. Сцена — коробка Drop, из которой
поднимаются те же значки: Тикток, инстаграм, глобус и пункт с карандашом.
Тикток и инстаграм открываются официальной https-ссылкой приложения.
"""
from __future__ import annotations

import html as html_lib

from services.links_widget_text import links_ui
from services.parcel_widget_html import BASE_CSS, paint

ACCENT = ("#D6FF4A", "214,255,74")

_NOTE = (
    "M19.59 6.69a4.83 4.83 0 0 1-3.77-4.25V2h-3.45v13.67a2.89 2.89 0 0 1-2.88 2.5"
    " 2.89 2.89 0 0 1-2.89-2.89 2.89 2.89 0 0 1 2.89-2.89c.28 0 .54.04.79.1V9.01"
    "a6.27 6.27 0 0 0-.79-.05 6.34 6.34 0 0 0-6.34 6.34 6.34 6.34 0 0 0 6.34 6.34"
    " 6.34 6.34 0 0 0 6.33-6.34V8.69a8.18 8.18 0 0 0 4.77 1.52V6.78a4.85 4.85 0 0 1-1-.09z"
)
_TT = (
    f'<svg viewBox="0 0 24 24"><path fill="#25F4EE" transform="translate(-.7 .5)" d="{_NOTE}"/>'
    f'<path fill="#FE2C55" transform="translate(.7 -.5)" d="{_NOTE}"/>'
    f'<path fill="#fff" d="{_NOTE}"/></svg>'
)
_IG = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2">'
    '<rect x="4" y="4" width="16" height="16" rx="5"/>'
    '<circle cx="12" cy="12" r="3.4"/>'
    '<circle cx="17.2" cy="6.8" r="1" fill="#fff" stroke="none"/></svg>'
)
_WEB = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="#D6FF4A" stroke-width="2">'
    '<circle cx="12" cy="12" r="8"/>'
    '<ellipse cx="12" cy="12" rx="3.4" ry="8"/>'
    '<path d="M4 12h16"/></svg>'
)
_SHOP = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="#E9C08A" stroke-width="2">'
    '<path d="M4 10l8-6 8 6v9H4z"/><path d="M10 19v-5h4v5"/></svg>'
)
_PEN = (
    '<svg class="pen" viewBox="0 0 24 24">'
    '<path fill="#D6FF4A" d="M14.2 3.4l6.4 6.4-9.8 9.8H4.4v-6.4z"/>'
    '<path fill="#16131C" d="M4.4 16.8l2.4 2.8.8-3.2-3.2-.8z"/>'
    '<path fill="#F6F3FB" d="M14.2 3.4l1.5-1.5a1.6 1.6 0 0 1 2.2 0l2.7 2.7a1.6 1.6 0 0 1 0 2.2l-1.5 1.5z"/>'
    "</svg>"
)

_SCENE_CSS = (
    ".s{height:112px}"
    ".bx{position:absolute;left:50%;bottom:18px;z-index:2;width:72px;height:44px;margin-left:-36px;"
    "border-radius:8px;background:#E9C08A}"
    ".bx::before{content:\"\";position:absolute;left:31px;top:0;bottom:0;width:10px;background:#C99A5E}"
    ".bx b{position:absolute;left:0;right:0;top:13px;text-align:center;font-size:.68em;"
    "font-weight:800;color:#16131C}"
    ".out{position:absolute;left:0;right:0;top:0;bottom:0;z-index:1}"
    ".out i{position:absolute;left:50%;bottom:26px;width:32px;height:28px;margin-left:-16px;"
    "display:flex;align-items:center;justify-content:center}"
    ".out i:last-child{width:52px;margin-left:-26px}"
    ".out svg{width:26px;height:26px}"
    ".n4 i:nth-child(1){--x:-108px}.n4 i:nth-child(2){--x:-36px}"
    ".n4 i:nth-child(3){--x:36px}.n4 i:nth-child(4){--x:108px}"
    ".n3 i:nth-child(1){--x:-78px}.n3 i:nth-child(2){--x:0px}.n3 i:nth-child(3){--x:78px}"
    ".go .out i{animation:fly 3.6s ease-in-out infinite}"
    ".go .out i:nth-child(2){animation-delay:.18s}"
    ".go .out i:nth-child(3){animation-delay:.36s}"
    ".go .out i:nth-child(4){animation-delay:.54s}"
    "@keyframes fly{0%,12%{transform:translateY(4px) scale(.12);opacity:0}"
    "28%{opacity:1}40%,70%{transform:translate(var(--x),-60px) scale(1);opacity:1}"
    "88%,100%{transform:translateY(4px) scale(.12);opacity:0}}"
    ".go .pen{animation:write 3.6s ease-in-out infinite}"
    "@keyframes write{0%,30%{transform:rotate(0)}45%{transform:rotate(-24deg)}"
    "60%{transform:rotate(14deg)}75%,100%{transform:rotate(0)}}"
)

_ROW_CSS = (
    ".u{margin:10px 16px 0;text-align:center;font-size:.95em;font-weight:800;color:#F6F3FB}"
    ".row{display:flex;gap:8px;margin:10px 8px 0}"
    ".row button{flex:1;width:auto;height:54px;margin:0;padding:0;background:#1C1828;color:#F6F3FB;"
    "display:flex;align-items:center;justify-content:center;gap:1px}"
    ".row svg{width:28px;height:28px;display:block}"
    "#pv{flex:1.25}"
    "#pv svg{width:22px;height:22px}"
)

_JS = (
    "var W=window.TelegramWidget,D=document,g=function(i){return D.getElementById(i)},"
    "s=g('s'),F=requestAnimationFrame;"
    "function H(t){try{W.HapticFeedback.impactOccurred(t||'light')}catch(e){}}"
    "s.onclick=function(){H('medium');s.className='s';F(function(){F(function(){s.className='s go'})})};"
    "g('tt').onclick=function(){H();W.openLink('@1')};"
    "g('ig').onclick=function(){H();W.openLink('@2')};"
    "g('web').onclick=function(){H();W.openLink('@3')};@4"
)


def _mark(inner: str) -> str:
    return f"<i>{inner}</i>"


def links_html(
    tiktok_url: str,
    instagram_url: str,
    site_url: str,
    pvz_url: str = "",
    lang: str | None = "ru",
) -> str:
    """pvz_url — https://t.me/… чата пункта. Пусто: значка пункта нет."""
    words = links_ui(lang)
    accent, rgb = ACCENT
    esc = html_lib.escape
    shop = _SHOP + _PEN
    scene = _mark(_TT) + _mark(_IG) + _mark(_WEB)
    spread = "n3"
    buttons = (
        f'<button id="tt" type="button" aria-label="{esc(words["tiktok"])}">{_TT}</button>'
        f'<button id="ig" type="button" aria-label="{esc(words["instagram"])}">{_IG}</button>'
        f'<button id="web" type="button" aria-label="{esc(words["site"])}">{_WEB}</button>'
    )
    chat_js = ""
    if pvz_url:
        scene += _mark(shop)
        spread = "n4"
        buttons += (
            f'<button id="pv" type="button" aria-label="{esc(words["support"])}">{shop}</button>'
        )
        chat_js = "g('pv').onclick=function(){H();W.openTelegramLink('@5')};"
    script = paint(_JS, accent, rgb)
    script = (
        script.replace("@1", tiktok_url)
        .replace("@2", instagram_url)
        .replace("@3", site_url)
        .replace("@4", chat_js)
        .replace("@5", pvz_url)
    )
    css = paint(BASE_CSS + _SCENE_CSS + _ROW_CSS, accent, rgb)
    return (
        "<body>"
        f'<div class="s go" id="s"><div class="out {spread}">{scene}</div>'
        '<div class="bx"><b>Drop</b></div><div class="fl"></div></div>'
        f'<p class="u">{esc(words["title"])}</p>'
        f'<div class="row">{buttons}</div>'
        f"<style>{css}</style>"
        f"<script>{script}</script>"
        "</body>"
    )
