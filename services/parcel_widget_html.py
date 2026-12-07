"""Вёрстка виджетов статуса посылок (Bot API 10.4). Без базы и сети.

Правила площадки: один HTML до 4096 байт после zlib 9, только системные шрифты,
без сети, анимация на CSS. Поэтому в каждую карточку кладём только её сцену.
"""
from __future__ import annotations

import html as html_lib
import re
import zlib

from services.parcel_widget_text import (
    package_word,
    place_chip,
    status_headline,
    theme_status,
    ui,
    widget_phrase,
)

__all__ = [
    "AT_PVZ", "IU", "READY", "TRANSIT", "MAX_TRACK_ROWS", "SORTING_HINT",
    "clean_name", "clean_track", "html_fits", "normalize_tracks", "package_word",
    "packed_size", "status_headline", "theme_status", "widget_html",
]

MAX_RAW_BYTES = 32768
MAX_PACKED_BYTES = 4096
MAX_TRACK_ROWS = 3  # выше 600 px пузырь обрезается, список держим коротким
MAX_NAME_CHARS = 36

IU, TRANSIT, AT_PVZ, READY = "IU_STOCK", "IN_TRANSIT", "AT_PVZ", "READY_FOR_PICKUP"

# акцент карточки: hex и те же каналы для rgba()
_ACCENTS = {
    IU: ("#D6FF4A", "214,255,74"),
    TRANSIT: ("#FFB020", "255,176,32"),
    AT_PVZ: ("#8B7CFF", "139,124,255"),
    READY: ("#00C896", "0,200,150"),
}

SORTING_HINT = ui("ru")["hint"]


def clean_track(track: str | None) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", str(track or ""))[:32]


def clean_name(name: str | None) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]", "", str(name or "")).strip()
    text = re.sub(r"\s+", " ", text)
    if len(text) <= MAX_NAME_CHARS:
        return text
    return text[: MAX_NAME_CHARS - 1].rstrip() + "…"


def package_title(row_or_item) -> str:
    """Метка клиента или описание из базы — как в Mini App."""
    if isinstance(row_or_item, dict):
        return clean_name(
            row_or_item.get("name")
            or row_or_item.get("custom_label")
            or row_or_item.get("label")
            or row_or_item.get("description")
        )
    return clean_name(
        getattr(row_or_item, "custom_label", None)
        or getattr(row_or_item, "description", None)
        or getattr(row_or_item, "name", None)
    )


def normalize_tracks(tracks: list | None) -> list[dict]:
    """Строка трека или dict/row с названием → [{track, name}, ...] без пустых треков."""
    items: list[dict] = []
    for raw in tracks or []:
        if isinstance(raw, dict):
            track = clean_track(raw.get("track") or raw.get("track_number"))
            name = package_title(raw)
        elif hasattr(raw, "track_number") or hasattr(raw, "track"):
            track = clean_track(getattr(raw, "track_number", None) or getattr(raw, "track", None))
            name = package_title(raw)
        else:
            track = clean_track(raw)
            name = ""
        if track:
            items.append({"track": track, "name": name})
    return items[:MAX_TRACK_ROWS]


BASE_CSS = (
    "body{margin:0;padding:0;padding-bottom:max(12px,env(safe-area-inset-bottom));"
    "background:#100D16;color:#F6F3FB;font-family:system-ui,sans-serif}"
    ".s{position:relative;height:140px;margin:8px 8px 0;border-radius:20px;overflow:hidden;"
    "background:radial-gradient(circle at 80% 0,rgba(@R,.24),#1C1828 70%)}"
    ".fl{position:absolute;left:0;right:0;bottom:0;height:23px;background:#15121C;"
    "border-top:1px solid #2C2638}"
    ".h{display:flex;align-items:center;gap:12px;padding:14px 16px 0}"
    "#n{font-size:3.4em;line-height:.9;font-weight:800;letter-spacing:-.04em;color:@A;"
    "font-variant-numeric:tabular-nums}"
    ".h p{flex:1;margin:0;font-size:1.05em;font-weight:700;line-height:1.25;letter-spacing:-.01em}"
    ".h i{width:8px;height:8px;margin-right:4px;border:solid #6E6680;border-width:0 2px 2px 0;"
    "transform:rotate(-45deg);transition:transform .25s}"
    ".on i{transform:rotate(45deg)}"
    "#l{margin:10px 8px 0;border-radius:14px;background:#1C1828;overflow:hidden}"
    "#l>div{padding:9px 12px;border-top:1px solid #2C2638}"
    "#l>div:first-child{border:0}"
    "#l .nm{margin:0 0 3px;font-size:.78em;font-weight:600;line-height:1.25;color:#F6F3FB;"
    "white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
    "#l .tr{font-family:ui-monospace,monospace;font-size:.8em;font-weight:600;color:#A79FB4;"
    "overflow:hidden;text-overflow:ellipsis}"
    "#l>div>span{font-family:system-ui,sans-serif;font-weight:500;color:#A79FB4;font-size:.82em}"
    ".u{margin:8px 16px 0;font-size:.84em;line-height:1.35;color:#A79FB4}"
    ".c{display:inline-block;margin:12px 16px 0;padding:6px 12px;border-radius:99px;"
    "background:rgba(@R,.14);color:@A;font-size:.8em;font-weight:700}"
    "button{display:block;width:calc(100% - 16px);margin:14px 8px 0;padding:13px;border:0;"
    "border-radius:16px;background:@A;color:#16131C;font-family:system-ui,sans-serif;"
    "font-size:1em;font-weight:800}"
    "button:active{transform:scale(.97)}"
    ".p{position:absolute;width:7px;height:7px;border-radius:2px;pointer-events:none;"
    "transition:transform .6s cubic-bezier(.2,.7,.3,1)}"
    ".k{position:absolute;width:28px;height:28px;border-radius:14px;background:@A}"
    ".k::after{content:\"\";position:absolute;left:10px;top:5px;width:6px;height:12px;"
    "border:solid #16131C;border-width:0 3px 3px 0;transform:rotate(45deg)}"
    ".go .k{animation:k .5s .9s both}"
    "@keyframes k{0%{transform:scale(0)}70%{transform:scale(1.25)}100%{transform:none}}"
    "@keyframes r{from{left:104%}to{left:-12%}}"
    "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
)

# Склад в Иу: коробки падают в штабель, по ним ходит луч сканера.
_IU_HTML = (
    '<em>义乌 · IU</em><div class="ra"></div><div class="ra rb"></div>'
    '<div class="w"><div class="x a"></div><div class="x b"></div><div class="x c"></div>'
    '<div class="k"></div></div><div class="z"></div><div class="fl"></div>'
)
_IU_CSS = (
    "em{position:absolute;left:14px;top:12px;font-style:normal;font-size:.72em;font-weight:700;"
    "letter-spacing:.08em;color:#6E6680}"
    ".ra{position:absolute;left:14px;bottom:24px;width:52px;height:84px;border:solid #2C2638;"
    "border-width:0 2px;background:repeating-linear-gradient(transparent,transparent 26px,"
    "#2C2638 26px,#2C2638 28px)}"
    ".ra::before,.ra::after{content:\"\";position:absolute;left:6px;top:10px;width:20px;"
    "height:16px;border-radius:3px;background:#2C2638}"
    ".ra::after{left:22px;top:42px;width:24px;height:12px}"
    ".rb{left:auto;right:14px}"
    ".w{position:absolute;left:50%;bottom:24px}"
    ".x{position:absolute;width:48px;height:40px;border-radius:7px;background:#E9C08A}"
    ".x::before{content:\"\";position:absolute;left:19px;width:10px;top:0;bottom:0;background:#C99A5E}"
    ".a{left:-52px;bottom:0}.b{left:2px;bottom:0}.c{left:-25px;bottom:41px}"
    ".go .x{animation:d .75s cubic-bezier(.3,.6,.4,1) both}"
    ".go .b{animation-delay:.15s}.go .c{animation-delay:.35s}"
    "@keyframes d{0%{transform:translateY(-170px)}55%{transform:translateY(3px) scale(1.08,.86)}"
    "75%{transform:translateY(-9px)}100%{transform:none}}"
    ".k{left:12px;bottom:68px}"
    ".z{position:absolute;top:14px;bottom:24px;width:3px;border-radius:2px;background:@A;"
    "box-shadow:0 0 14px 2px @A;animation:z 2.4s ease-in-out infinite alternate}"
    "@keyframes z{from{left:12%}to{left:88%}}"
)

_FAR = "l40-42 36 24 44-38 50 34 40-20 50 28 60 14"
_NEAR = "l30-24 40 16 50-30 60 24 50-14 90 28"

# Дорога: горы едут назад в два слоя, фургон Drop покачивается и крутит колёса.
_TRANSIT_HTML = (
    '<div class="su"></div>'
    f'<svg class="m f" viewBox="0 0 960 70"><path d="M0 70{_FAR * 3}z"/></svg>'
    f'<svg class="m e" viewBox="0 0 960 46"><path d="M0 46{_NEAR * 3}z"/></svg>'
    '<div class="wi"></div><div class="wi wj"></div>'
    '<div class="fl"><i></i><i></i><i></i><i></i></div>'
    '<div class="t"><div class="j"><div class="g">Drop</div><div class="q"></div>'
    '<div class="o"></div><div class="o v"></div></div></div>'
)
_TRANSIT_CSS = (
    ".su{position:absolute;right:26px;top:16px;width:30px;height:30px;border-radius:15px;"
    "background:@A;box-shadow:0 0 24px 4px rgba(@R,.5)}"
    ".m{position:absolute;left:0;bottom:24px;width:960px}"
    ".f{height:70px;fill:#2A2338;animation:m 16s linear infinite}"
    ".e{height:46px;fill:#372F49;animation:m 7s linear infinite}"
    "@keyframes m{to{transform:translateX(-320px)}}"
    ".wi{position:absolute;top:44px;width:34px;height:2px;border-radius:1px;background:#4A4260;"
    "animation:r .9s linear infinite}"
    ".wj{top:70px;width:22px;animation-delay:-.5s}"
    ".fl i{position:absolute;top:10px;width:22px;height:3px;border-radius:2px;background:#4A4260;"
    "animation:r 1.1s linear infinite}"
    ".fl i:nth-child(2){animation-delay:-.275s}.fl i:nth-child(3){animation-delay:-.55s}"
    ".fl i:nth-child(4){animation-delay:-.825s}"
    ".t{position:absolute;left:50%;bottom:19px;margin-left:-56px;width:112px;height:60px;"
    "animation:b .45s ease-in-out infinite alternate}"
    "@keyframes b{to{transform:translateY(-2px)}}"
    ".j{position:absolute;left:0;top:0;width:112px;height:60px}"
    ".go .j{animation:j .7s ease-out}"
    "@keyframes j{30%{transform:translateY(-24px) rotate(-7deg)}60%{transform:rotate(3deg)}"
    "80%{transform:translateY(-5px)}}"
    ".g{position:absolute;left:0;bottom:12px;width:74px;height:42px;border-radius:9px;"
    "background:@A;color:#16131C;font-weight:800;text-align:center;line-height:42px;"
    "letter-spacing:-.02em}"
    ".q{position:absolute;left:77px;bottom:12px;width:33px;height:32px;"
    "border-radius:7px 14px 7px 7px;background:#F6F3FB}"
    ".q::before{content:\"\";position:absolute;right:5px;top:6px;width:15px;height:11px;"
    "border-radius:3px;background:#241E30}"
    ".o{position:absolute;left:10px;bottom:0;width:18px;height:18px;border-radius:12px;"
    "border:3px solid #100D16;background:#3A3350;animation:o .5s linear infinite}"
    ".o::before{content:\"\";position:absolute;left:2px;top:6px;width:6px;height:6px;"
    "border-radius:3px;background:#F6F3FB}"
    ".v{left:80px}"
    "@keyframes o{to{transform:rotate(360deg)}}"
)

# Сортировка: коробки с ленты по очереди занимают ячейки стеллажа.
_PVZ_HTML = (
    '<div class="f">' + '<div class="ce"><div></div></div>' * 8 + "</div>"
    '<div class="mv"></div><div class="mv mw"></div><div class="fl"></div>'
)
_PVZ_CSS = (
    ".f{position:absolute;left:50%;top:12px;margin-left:-90px;width:180px;display:flex;"
    "flex-wrap:wrap;gap:6px}"
    ".go .f{animation:wg .5s}"
    "@keyframes wg{25%{transform:rotate(-3deg)}75%{transform:rotate(3deg)}}"
    ".ce{width:40px;height:40px;border-radius:10px;background:#241E30}"
    ".ce div{margin:6px;height:28px;border-radius:6px;background:#E9C08A;"
    "animation:c 4.2s infinite both}"
    ".ce:nth-child(3n) div{background:@A}"
    ".ce:nth-child(2) div{animation-delay:.9s}.ce:nth-child(3) div{animation-delay:.3s}"
    ".ce:nth-child(4) div{animation-delay:1.5s}.ce:nth-child(5) div{animation-delay:1.2s}"
    ".ce:nth-child(6) div{animation-delay:.6s}.ce:nth-child(7) div{animation-delay:2.1s}"
    ".ce:nth-child(8) div{animation-delay:1.8s}"
    "@keyframes c{0%{transform:scale(0)}5%{transform:scale(1.2)}9%,82%{transform:none}"
    "90%,100%{transform:scale(0)}}"
    ".mv{position:absolute;bottom:24px;width:22px;height:16px;border-radius:4px;"
    "background:#E9C08A;animation:r 3.2s linear infinite reverse}"
    ".mw{background:@A;animation-delay:-1.6s}"
)

# Готово к выдаче: посылка подпрыгивает, от неё расходятся кольца.
_READY_HTML = (
    '<div class="ri"></div><div class="ri rj"></div><div class="sh"></div>'
    '<div class="j"><div class="bx"><div class="k"></div></div></div>'
    '<div class="sp"></div><div class="sp sq"></div><div class="sp sr"></div><div class="sp ss"></div>'
    '<div class="fl"></div>'
)
_READY_CSS = (
    ".ri{position:absolute;left:50%;top:50%;width:70px;height:70px;margin:-37px;border-radius:50%;"
    "border:2px solid @A;animation:ri 2.2s ease-out infinite}"
    ".rj{animation-delay:-1.1s}"
    "@keyframes ri{from{transform:scale(.7)}to{transform:scale(2.7);border-color:rgba(@R,0)}}"
    ".sh{position:absolute;left:50%;bottom:19px;width:60px;height:10px;margin-left:-30px;"
    "border-radius:50%;background:#0A080E;animation:sh .55s ease-out infinite alternate}"
    "@keyframes sh{to{transform:scale(.55)}}"
    ".j{position:absolute;left:50%;bottom:24px;margin-left:-32px;width:64px;height:54px}"
    ".go .j{animation:j .7s ease-out}"
    "@keyframes j{35%{transform:translateY(-26px) rotate(-10deg)}70%{transform:rotate(6deg)}}"
    ".bx{position:absolute;left:0;top:0;width:64px;height:54px;border-radius:9px;"
    "background:#E9C08A;animation:bo .55s ease-out infinite alternate}"
    ".bx::before{content:\"\";position:absolute;left:26px;width:12px;top:0;bottom:0;background:#C99A5E}"
    "@keyframes bo{from{transform:translateY(2px) scale(1.06,.92)}"
    "to{transform:translateY(-18px) scale(.97,1.04)}}"
    ".k{right:-10px;top:-10px}"
)
# Четыре искры по углам сцены: общие для «готово к выдаче» и «получено».
SPARK_CSS = (
    ".sp{position:absolute;left:20%;top:26px;width:8px;height:8px;border-radius:2px;"
    "background:@A;animation:sp 1.6s ease-in-out infinite}"
    ".sq{left:auto;right:18%;top:40px;background:#F6F3FB;animation-delay:-.5s}"
    ".sr{left:28%;top:84px;background:#F6F3FB;animation-delay:-.9s}"
    ".ss{left:auto;right:27%;top:76px;animation-delay:-1.3s}"
    "@keyframes sp{0%,100%{transform:rotate(45deg) scale(0)}50%{transform:rotate(45deg) scale(1)}}"
)

_SCENES = {
    IU: (_IU_HTML, _IU_CSS),
    TRANSIT: (_TRANSIT_HTML, _TRANSIT_CSS),
    AT_PVZ: (_PVZ_HTML, _PVZ_CSS),
    READY: (_READY_HTML, _READY_CSS + SPARK_CSS),
}

# Счётчик добегает до числа, тап по сцене запускает её заново и сыплет искры,
# тап по строке с числом раскрывает список треков.
JS_HEAD = (
    "var W=window.TelegramWidget,D=document,g=function(i){return D.getElementById(i)},"
    "s=g('s'),l=g('l'),n=g('n'),N=@N,k=0,F=requestAnimationFrame;"
    "function H(t){try{W.HapticFeedback.impactOccurred(t||'light')}catch(e){}}"
    "var t=setInterval(function(){k+=Math.ceil(N/14);if(k>=N){k=N;clearInterval(t)}"
    "n.textContent=k},45);"
)
_JS_TRACKS = (
    "g('h').onclick=function(){var o=l.style.display=='none';l.style.display=o?'block':'none';"
    "this.className=o?'h on':'h';H()};"
    "g('o').onclick=function(){W.openTelegramLink('@U')};"
)
JS_SCENE = (
    "s.onclick=function(e){H('medium');s.className='s';"
    "var r=s.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,a=[];"
    "if(!(x>=0)){x=r.width/2;y=70}"
    "for(var i=0;i<12;i++){var p=D.createElement('div');p.className='p';p.style.left=x+'px';"
    "p.style.top=y+'px';p.style.background=i%3?'@A':'#fff';s.appendChild(p);a.push(p)}"
    "F(function(){F(function(){s.className='s go';a.forEach(function(p,i){"
    "var w=i/12*6.283,d=34+Math.random()*34;"
    "p.style.transform='translate('+Math.cos(w)*d+'px,'+Math.sin(w)*d+'px) rotate(180deg) scale(0)'"
    "})})});"
    "setTimeout(function(){a.forEach(function(p){if(p.parentNode)s.removeChild(p)})},750)};"
)
_SCRIPT = JS_HEAD + _JS_TRACKS + JS_SCENE


def paint(text: str, accent: str, rgb: str) -> str:
    """Подставляет акцент карточки: @A — hex, @R — те же каналы для rgba()."""
    return text.replace("@A", accent).replace("@R", rgb)


def _track_row_html(item: dict) -> str:
    track = item["track"]
    name = item.get("name") or ""
    title = f'<p class="nm">{html_lib.escape(name)}</p>' if name else ""
    return f'<div data-t="{track}">{title}<div class="tr">{track}</div></div>'


def widget_html(
    status: str | None,
    count: int,
    tracks: list | None = None,
    pvz: str | None = None,
    app_url: str = "",
    lang: str | None = "ru",
) -> str:
    code = theme_status(status)
    n = max(1, int(count or 1))
    words = ui(lang)
    accent, rgb = _ACCENTS[code]
    scene_html, scene_css = _SCENES[code]
    esc = html_lib.escape

    shown = normalize_tracks(tracks)
    rows = "".join(_track_row_html(item) for item in shown)
    rest = n - len(shown)
    if shown and rest > 0:
        rows += f"<div><span>{esc(words['more'].format(n=rest))}</span></div>"

    phrase = esc(widget_phrase(code, n, lang))
    hint = f'<p class="u">{esc(words["hint"])}</p>' if code == AT_PVZ else ""
    arrow = "<i></i>" if shown else ""

    script = paint(_SCRIPT, accent, rgb).replace("@N", str(n)).replace("@U", app_url)
    return (
        "<body>"
        f'<div class="s go" id="s">{scene_html}</div>'
        f'<div class="h" id="h"><b id="n">{n}</b><p>{phrase}</p>{arrow}</div>'
        f'<div id="l" style="display:none">{rows}</div>'
        f"{hint}"
        f'<div class="c">{esc(place_chip(code, pvz, lang))}</div>'
        f'<button id="o" type="button">{esc(words["button"])}</button>'
        f"<style>{paint(BASE_CSS + scene_css, accent, rgb)}</style>"
        f"<script>{script}</script>"
        "</body>"
    )


def packed_size(html: str) -> int:
    return len(zlib.compress(html.encode("utf-8"), 9))


def html_fits(html: str) -> bool:
    return len(html.encode("utf-8")) <= MAX_RAW_BYTES and packed_size(html) <= MAX_PACKED_BYTES
