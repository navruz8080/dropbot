"""Вёрстка карточки «посылки получены, оцените выдачу». Без базы и сети.

Стиль тот же, что у карточек статуса: общая основа и сцена на 140 px.
Оценка в самой карточке не сохраняется (виджету нельзя в сеть): звёзды
запоминают выбор, а кнопка открывает форму отзыва в Mini App уже с ним.
"""
from __future__ import annotations

import html as html_lib

from services.parcel_widget_html import BASE_CSS, JS_HEAD, JS_SCENE, SPARK_CSS, paint
from services.parcel_widget_text import review_phrase, review_ui

STARS = 5
ACCENT = ("#FFD23F", "255,210,63")

_STAR = (
    '<svg viewBox="0 0 24 24"><path d="M12 2l2.9 6.9 7.4.6-5.6 4.9 1.7 7.2L12 17.8'
    'l-6.4 3.8 1.7-7.2L1.7 9.5l7.4-.6z"/></svg>'
)

# Из раскрытой коробки вылетает звезда и парит над ней.
_SCENE_HTML = (
    f'<div class="j">{_STAR}</div><div class="b"></div>'
    '<div class="sp"></div><div class="sp sq"></div><div class="sp sr"></div><div class="sp ss"></div>'
    '<div class="fl"></div>'
)
_SCENE_CSS = (
    ".j{position:absolute;left:50%;bottom:66px;margin-left:-24px;width:48px;height:48px}"
    ".go .j{animation:j .9s cubic-bezier(.3,.6,.4,1) both}"
    "@keyframes j{0%{transform:translateY(46px) scale(.3) rotate(-90deg)}"
    "60%{transform:translateY(-10px) scale(1.15) rotate(8deg)}80%{transform:translateY(3px)}"
    "100%{transform:none}}"
    ".j svg{display:block;width:48px;height:48px;fill:@A;"
    "animation:fb 1.6s ease-in-out infinite alternate}"
    "@keyframes fb{from{transform:translateY(3px) rotate(-6deg)}"
    "to{transform:translateY(-5px) rotate(6deg)}}"
    ".b{position:absolute;left:50%;bottom:24px;margin-left:-36px;width:72px;height:44px;"
    "border-radius:4px 4px 9px 9px;"
    "background:linear-gradient(90deg,#E9C08A 42%,#C99A5E 42%,#C99A5E 58%,#E9C08A 58%)}"
    ".b::before,.b::after{content:\"\";position:absolute;top:-5px;width:34px;height:9px;"
    "border-radius:4px;background:#C99A5E}"
    ".b::before{left:-30px;transform-origin:100% 50%;transform:rotate(28deg)}"
    ".b::after{right:-30px;transform-origin:0 50%;transform:rotate(-28deg)}"
)

# Звёзды оценки: пока не выбрано, по ним идёт волна, выбранные загораются по очереди.
_RATE_CSS = (
    ".r{margin:12px 8px 0;padding:12px 0 14px;border-radius:16px;background:#1C1828;"
    "text-align:center}"
    ".r p{margin:0 0 8px;font-size:.88em;font-weight:600;color:#A79FB4}"
    "#r{display:flex;justify-content:center;gap:6px}"
    "#r i{width:42px;height:42px;animation:w 2.6s ease-in-out infinite}"
    "#r i:nth-child(2){animation-delay:.12s}#r i:nth-child(3){animation-delay:.24s}"
    "#r i:nth-child(4){animation-delay:.36s}#r i:nth-child(5){animation-delay:.48s}"
    "#r svg{display:block;width:42px;height:42px;fill:#4A4260}"
    "@keyframes w{0%,36%,100%{transform:none}18%{transform:translateY(-6px) scale(1.14)}}"
    "#r .of{animation:none}"
    "#r .on{animation:pp .45s both}"
    "#r .on svg{fill:@A}"
    "@keyframes pp{0%{transform:scale(.6)}60%{transform:scale(1.3)}100%{transform:none}}"
)

# Тап по звезде запоминает оценку и запускает сцену заново; кнопка несёт оценку в Mini App.
_JS_STARS = (
    "var R=0,b=g('r').children;"
    "for(var i=0;i<b.length;i++)b[i].onclick=(function(v){return function(){R=v;"
    "for(var j=0;j<b.length;j++)b[j].className='of';"
    "F(function(){F(function(){for(var j=0;j<v;j++){b[j].style.animationDelay=j*50+'ms';"
    "b[j].className='on'}})});s.onclick({})}})(i+1);"
    "g('o').onclick=function(){W.openTelegramLink('@U'+(R||''))};"
)


def review_html(count: int, app_url: str = "", lang: str | None = "ru") -> str:
    """app_url — ссылка на Mini App с startapp=review; выбранная оценка дописывается цифрой."""
    n = max(1, int(count or 1))
    words = review_ui(lang)
    accent, rgb = ACCENT
    esc = html_lib.escape
    script = paint(JS_HEAD + JS_SCENE + _JS_STARS, accent, rgb).replace("@N", str(n)).replace("@U", app_url)
    css = paint(BASE_CSS + _SCENE_CSS + SPARK_CSS + _RATE_CSS, accent, rgb)
    return (
        "<body>"
        f'<div class="s go" id="s">{_SCENE_HTML}</div>'
        f'<div class="h" id="h"><b id="n">{n}</b><p>{esc(review_phrase(n, lang))}</p></div>'
        f'<p class="u">{esc(words["thanks"])}</p>'
        f'<div class="r"><p>{esc(words["question"])}</p>'
        f'<div id="r">{("<i>" + _STAR + "</i>") * STARS}</div></div>'
        f'<button id="o" type="button">{esc(words["button"])}</button>'
        f"<style>{css}</style>"
        f"<script>{script}</script>"
        "</body>"
    )
