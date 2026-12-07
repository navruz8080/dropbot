(function () {
  const TG_APP = "https://t.me/cargo365plus_bot?startapp"
  const TG_SUPPORT = "https://t.me/droptj_support"
  const TG_CHANNEL = "https://t.me/dropcargo"
  const IG = "https://www.instagram.com/droptjk/"
  const LANG_KEY = "drop_site_lang"
  const THEME_KEY = "drop_site_theme"
  const BEADS = ["#D6FF4A", "#FFB020", "#FF4F8B", "#8B7CFF"]
  const ROUTES = {
    "/": "home",
    "/uslugi": "services",
    "/sotrudnichestvo": "partners",
    "/zapreshhenka": "prohibited",
    "/privacy": "privacy",
  }

  const $ = (id) => document.getElementById(id)

  function readLang() {
    try {
      const s = localStorage.getItem(LANG_KEY)
      if (s === "ru" || s === "tj" || s === "uz") return s
    } catch (_) {}
    return "ru"
  }

  let lang = readLang()
  let beadN = 0

  function resetBeads() { beadN = 0 }

  function art(name) {
    const color = BEADS[beadN++ % BEADS.length]
    return `<span class="bead" style="background:${color}">${ico(name)}</span>`
  }

  function themeNow() {
    return document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark"
  }

  function paintTheme(next) {
    document.documentElement.setAttribute("data-theme", next)
    const meta = document.querySelector('meta[name="theme-color"]')
    if (meta) meta.setAttribute("content", next === "light" ? "#F4F1FB" : "#100D16")
    try { localStorage.setItem(THEME_KEY, next) } catch (_) {}
  }

  const SUN = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>`
  const MOON = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 14.5A8.5 8.5 0 1 1 9.5 3 7 7 0 0 0 21 14.5z"/></svg>`

  function t(key) {
    const dict = window.SITE_I18N[lang] || window.SITE_I18N.ru
    return dict[key] ?? window.SITE_I18N.ru[key] ?? key
  }

  function setLang(code) {
    lang = code
    try { localStorage.setItem(LANG_KEY, code) } catch (_) {}
    document.documentElement.lang = code === "tj" ? "tg" : code
    render()
  }

  function pathOf() {
    let p = location.pathname.replace(/\/+$/, "") || "/"
    if (p === "/index.html") p = "/"
    return p
  }

  function go(href, ev) {
    if (ev) ev.preventDefault()
    if (location.pathname !== href) history.pushState({}, "", href)
    window.scrollTo(0, 0)
    render()
  }

  function ico(name) {
    return (window.SITE_ICONS && window.SITE_ICONS[name]) || ""
  }

  function tile(name, title, text) {
    return `<div class="card tile">
      ${art(name)}
      <div><b>${title}</b><span>${text}</span></div>
    </div>`
  }

  function header() {
    const p = pathOf()
    const link = (href, key) =>
      `<a href="${href}" class="${p === href ? "is-on" : ""}" data-go="${href}">${t(key)}</a>`
    const dark = themeNow() === "dark"
    return `<div class="wrap top-inner">
      <a class="logo" href="/" data-go="/" aria-label="Drop tjk"><img class="logo-mark" src="/img/logo.jpg?v=2" alt="Drop tjk"></a>
      <div class="tools">
        <div class="langs">
          ${["ru", "tj", "uz"].map((c) =>
            `<button type="button" class="${lang === c ? "is-on" : ""}" data-lang="${c}">${c.toUpperCase()}</button>`
          ).join("")}
        </div>
        <button type="button" class="theme-btn" data-theme-btn aria-label="${t(dark ? "theme_to_light" : "theme_to_dark")}">${dark ? SUN : MOON}</button>
        <a class="btn top-cta" href="${TG_APP}">${t("open")}</a>
      </div>
      <nav class="nav">
        ${link("/", "nav_home")}
        ${link("/uslugi", "nav_svc")}
        ${link("/sotrudnichestvo", "nav_part")}
        ${link("/zapreshhenka", "nav_ban")}
      </nav>
    </div>`
  }

  function footer() {
    return `<div class="wrap foot">
      ${t("foot")}<br>
      <a href="${TG_APP}">${t("open")}</a>
      · <a href="/privacy" data-go="/privacy">${t("privacy_title")}</a>
      · <a href="${TG_CHANNEL}">Telegram</a>
      · <a href="${IG}">Instagram</a>
      · <a href="${TG_SUPPORT}">@droptj_support</a>
    </div>`
  }

  function home() {
    resetBeads()
    return `
      <section class="hero">
        <p class="kicker">Drop</p>
        <h1>${t("hero_t")}</h1>
        <p class="sub">${t("hero_d")}</p>
        <a class="btn" href="${TG_APP}">${t("open")}</a>
      </section>
      <h2 class="sec">${t("how")}</h2>
      <div class="card">
        ${[
          ["how1", "how1_t", "how1"],
          ["how2", "how2_t", "how2"],
          ["how3", "how3_t", "how3"],
          ["how4", "how4_t", "how4"],
        ].map(([ic, a, b]) => `<div class="step">${art(ic)}<div><b>${t(a)}</b><span>${t(b)}</span></div></div>`).join("")}
      </div>
      <h2 class="sec">${t("offer")}</h2>
      <div class="grid-2">
        ${tile("cargo", t("o1_t"), t("o1"))}
        ${tile("address", t("o2_t"), t("o2"))}
        ${tile("tracks", t("o3_t"), t("o3"))}
        ${tile("pvz", t("o4_t"), t("o4"))}
        ${tile("extra", t("o5_t"), t("o5"))}
        ${tile("bonus", t("o6_t"), t("o6"))}
      </div>
      <p style="margin:14px 0 0"><a class="btn btn-ghost" href="/uslugi" data-go="/uslugi">${t("offer_more")}</a></p>
      <h2 class="sec">${t("easy")}</h2>
      <div class="card">
        ${[
          ["easy1", "e1_t", "e1"],
          ["easy2", "e2_t", "e2"],
          ["easy3", "e3_t", "e3"],
          ["easy4", "e4_t", "e4"],
        ].map(([ic, a, b]) => `<div class="step">${art(ic)}<div><b>${t(a)}</b><span>${t(b)}</span></div></div>`).join("")}
      </div>
      <h2 class="sec">${t("part_teaser")}</h2>
      <div class="card pad">
        <p style="margin:0 0 12px;font-size:14px;line-height:1.45">${t("part_lead")}</p>
        <a class="btn" href="/sotrudnichestvo" data-go="/sotrudnichestvo">${t("part_btn")}</a>
      </div>
      <h2 class="sec">${t("pvz")}</h2>
      <div class="grid-2">
        ${tile("pvz", t("pvz1_t"), t("pvz1"))}
        ${tile("pvz2", t("pvz2_t"), t("pvz2"))}
      </div>
      <h2 class="sec">${t("contacts")}</h2>
      <div class="card">
        <a class="row" href="${TG_CHANNEL}"><span class="bead" style="background:#D6FF4A">${ico("channel")}</span><div><p class="t">${t("c_tg")}</p><p class="d">@dropcargo</p></div></a>
        <a class="row" href="${IG}"><span class="bead" style="background:#FF4F8B">${ico("insta")}</span><div><p class="t">${t("c_ig")}</p><p class="d">@droptjk</p></div></a>
        <a class="row" href="${TG_SUPPORT}"><span class="bead" style="background:#8B7CFF">${ico("support")}</span><div><p class="t">${t("c_sup")}</p><p class="d">@droptj_support</p></div></a>
      </div>`
  }

  function services() {
    resetBeads()
    return `
      <h1 class="page-h">${t("svc_t")}</h1>
      <p class="lead">${t("svc_d")}</p>
      <h2 class="sec">${t("svc_main")}</h2>
      <div class="grid-2">
        ${tile("cargo", t("o1_t"), t("o1"))}
        ${tile("address", t("o2_t"), t("o2"))}
        ${tile("tracks", t("o3_t"), t("o3"))}
        ${tile("pvz", t("o4_t"), t("o4"))}
        ${tile("shops", t("shops_t"), t("shops"))}
      </div>
      <h2 class="sec">${t("svc_extra")}</h2>
      <div class="grid-2">
        ${tile("insurance", t("ins_t"), t("ins"))}
        ${tile("repack", t("rep_t"), t("rep"))}
        ${tile("inspect", t("match_t"), t("match"))}
        ${tile("power", t("work_t"), t("work"))}
      </div>
      <p class="lead" style="margin-top:12px">${t("extra_note")}</p>
      <h2 class="sec">${t("also")}</h2>
      <div class="grid-2">
        ${tile("market", t("mkt_t"), t("mkt"))}
        ${tile("bonus", t("ref_t"), t("ref"))}
      </div>
      <p style="margin-top:18px"><a class="btn btn-lg" href="${TG_APP}">${t("open")}</a></p>`
  }

  function partners() {
    resetBeads()
    return `
      <h1 class="page-h">${t("part_t")}</h1>
      <p class="lead">${t("part_d")}</p>
      <div class="grid-2">
        ${tile("shop", t("p_shop_t"), t("p_shop"))}
        ${tile("blog", t("p_blog_t"), t("p_blog"))}
        ${tile("pvz2", t("p_pvz_t"), t("p_pvz"))}
      </div>
      <h2 class="sec">${t("f_send")}</h2>
      <form class="card pad" id="part-form">
        <label class="field"><span>${t("f_name")}</span>
          <input name="name" required placeholder="${t("ph_name")}"></label>
        <label class="field"><span>${t("f_tg")}</span>
          <input name="tg" required placeholder="${t("ph_tg")}"></label>
        <label class="field"><span>${t("f_type")}</span>
          <select name="type">
            <option value="${t("p_shop_t")}">${t("p_shop_t")}</option>
            <option value="${t("p_blog_t")}">${t("p_blog_t")}</option>
            <option value="${t("p_pvz_t")}">${t("p_pvz_t")}</option>
          </select></label>
        <label class="field"><span>${t("f_msg")}</span>
          <textarea name="msg" placeholder="${t("ph_msg")}"></textarea></label>
        <button class="btn btn-lg" type="submit">${t("f_send")}</button>
        <p class="ok-note" id="part-ok">${t("f_ok")}</p>
      </form>`
  }

  function prohibited() {
    const dict = window.SITE_I18N[lang] || window.SITE_I18N.ru
    const list = (items) => items.map(([a, b]) =>
      `<div class="row"><div><p class="t">${a}</p><p class="d">${b}</p></div></div>`
    ).join("")
    return `
      <h1 class="page-h">${t("ban_t")}</h1>
      <p class="lead">${t("ban_d")}</p>
      <div class="warn">${t("ban_warn")}</div>
      <h2 class="sec">${t("ban_list")}</h2>
      <div class="card">${list(dict.banned)}</div>
      <h2 class="sec">${t("lim_list")}</h2>
      <div class="card">${list(dict.limited)}</div>
      <p style="margin-top:18px"><a class="btn btn-lg" href="${TG_SUPPORT}">${t("c_sup")}</a></p>`
  }

  function privacy() {
    const blocks = ["who", "what", "why", "share", "bonus", "hold", "keep", "rights", "kids", "change"]
    return `
      <h1 class="page-h">${t("privacy_title")}</h1>
      <p class="lead">${t("privacy_updated")}</p>
      <p class="lead">${t("privacy_intro")}</p>
      ${blocks.map((id) =>
        `<div class="legal-block"><h2>${t(`privacy_${id}_h`)}</h2><p>${String(t(`privacy_${id}`)).replace(/\n/g, "<br>")}</p></div>`
      ).join("")}
      <p style="margin-top:18px"><a class="btn btn-lg" href="${TG_SUPPORT}">${t("c_sup")}</a></p>`
  }

  const SCENES = {
    home: `
      <svg class="geo-tr" viewBox="0 0 360 300" fill="none">
        <path class="g1" stroke-width="1.6" d="M48 78 L168 132 L78 168 Z"/>
        <path class="g2" stroke-width="1.6" d="M168 132 L236 96 L278 148 L186 176 Z"/>
        <path class="g1" stroke-width="1.6" d="M236 96 L292 42 L318 58 L274 86"/>
        <path class="g2" stroke-width="1.5" d="M186 176 L118 248 L176 168"/>
        <path class="g3" stroke-width="1.1" d="M168 132 L186 176 M236 96 L186 176"/>
      </svg>
      <svg class="geo-bl" viewBox="0 0 280 280" fill="none">
        <g class="g3" stroke-width="1.1">
          <path d="M40 40 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
          <path d="M94 40 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
          <path d="M148 40 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
          <path d="M40 94 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
          <path d="M94 94 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
          <path d="M148 94 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
          <path d="M40 148 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
          <path d="M94 148 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
          <path d="M148 148 h36 l18 18 l-18 18 h-36 l-18-18 Z"/>
        </g>
      </svg>`,
    services: `
      <svg class="geo-tr" viewBox="0 0 360 340" fill="none">
        <path class="g1" stroke-width="1.6" d="M180 36 L300 96 L180 156 L60 96 Z"/>
        <path class="g1" stroke-width="1.6" d="M180 156 L300 96 L300 196 L180 256 Z"/>
        <path class="g2" stroke-width="1.6" d="M180 156 L60 96 L60 196 L180 256 Z"/>
        <path class="g3" stroke-width="1.4" d="M180 118 L250 154 L180 190 L110 154 Z"/>
        <path class="g4" stroke-width="1.4" d="M70 200 L150 150 L210 190 L130 240 Z"/>
        <path class="g5" stroke-width="1.4" d="M200 230 L280 180 L330 220 L250 270 Z"/>
      </svg>
      <svg class="geo-bl" viewBox="0 0 240 240" fill="none">
        <path class="g2" stroke-width="1.5" d="M30 150 L110 40 L190 150 Z"/>
        <path class="g1" stroke-width="1.5" d="M110 40 L190 150 L110 190 L30 150 Z"/>
        <path class="g4" stroke-width="1.3" d="M110 100 L150 150 L110 170 L70 150 Z"/>
      </svg>`,
    partners: `
      <svg class="geo-tr" viewBox="0 0 360 300" fill="none">
        <path class="g1" stroke-width="1.5" d="M40 230 A150 150 0 0 1 320 230"/>
        <path class="g2" stroke-width="1.2" d="M180 230 L70 120 M180 230 L110 78 M180 230 L180 70 M180 230 L250 78 M180 230 L290 120"/>
        <path class="g3" stroke-width="1.2" d="M70 120 A40 40 0 0 1 110 78 M250 78 A40 40 0 0 1 290 120"/>
        <path class="g4" stroke-width="1.4" d="M150 250 h60 l30 30 l-30 30 h-60 l-30-30 Z"/>
      </svg>
      <svg class="geo-bl" viewBox="0 0 260 220" fill="none">
        <path class="g5" stroke-width="1.5" d="M30 170 A110 110 0 0 1 230 170"/>
        <path class="g3" stroke-width="1.2" d="M130 170 L50 90 M130 170 L90 55 M130 170 L130 48 M130 170 L170 55 M130 170 L210 90"/>
      </svg>`,
    prohibited: `
      <svg class="geo-tr" viewBox="0 0 320 320" fill="none">
        <rect class="g2" x="48" y="48" width="220" height="220" stroke-width="1.7"/>
        <rect class="g2" x="70" y="70" width="176" height="176" stroke-width="1.2"/>
        <path class="g1" stroke-width="1.6" d="M108 108 L208 208 M208 108 L108 208"/>
        <path class="g3" stroke-width="1.1" d="M128 158 h60 M158 128 v60"/>
      </svg>
      <svg class="geo-bl" viewBox="0 0 240 200" fill="none">
        <path class="g5" stroke-width="1.4" d="M20 100 H80 L100 40 L140 160 L160 100 H220"/>
        <path class="g3" stroke-width="1.1" d="M40 40 h24 l12 12 l-12 12 h-24 l-12-12 Z M76 40 h24 l12 12 l-12 12 h-24 l-12-12 Z"/>
      </svg>`,
    privacy: `
      <svg class="geo-tr" viewBox="0 0 340 300" fill="none">
        <path class="g1" stroke-width="1.6" d="M40 70 H300 V250 H40 Z"/>
        <path class="g2" stroke-width="1.5" d="M40 70 L170 170 L300 70"/>
        <path class="g4" stroke-width="1.3" d="M40 250 L120 170 M300 250 L220 170"/>
        <path class="g3" stroke-width="1.2" d="M170 40 L210 80 L170 120 L130 80 Z"/>
      </svg>
      <svg class="geo-bl" viewBox="0 0 240 240" fill="none">
        <path class="g4" stroke-width="1.5" d="M120 24 L208 70 V150 L120 210 L32 150 V70 Z"/>
        <path class="g1" stroke-width="1.3" d="M120 58 L176 90 V142 L120 178 L64 142 V90 Z"/>
        <path class="g3" stroke-width="1.1" d="M120 92 L148 108 V136 L120 152 L92 136 V108 Z"/>
      </svg>`,
  }

  function paintScene() {
    const id = ROUTES[pathOf()] || "home"
    const el = $("scene")
    if (el) el.innerHTML = SCENES[id] || SCENES.home
  }

  function page() {
    const id = ROUTES[pathOf()] || "home"
    if (id === "services") return services()
    if (id === "partners") return partners()
    if (id === "prohibited") return prohibited()
    if (id === "privacy") return privacy()
    return home()
  }

  function titles() {
    const id = ROUTES[pathOf()] || "home"
    const map = { home: t("hero_t"), services: t("svc_t"), partners: t("part_t"), prohibited: t("ban_t"), privacy: t("privacy_title") }
    document.title = `Drop · ${map[id] || "Drop"}`
  }

  function bind() {
    document.querySelectorAll("[data-go]").forEach((el) => {
      el.addEventListener("click", (e) => go(el.getAttribute("data-go"), e))
    })
    document.querySelectorAll("[data-lang]").forEach((el) => {
      el.addEventListener("click", () => setLang(el.getAttribute("data-lang")))
    })
    document.querySelectorAll("[data-theme-btn]").forEach((el) => {
      el.addEventListener("click", () => {
        paintTheme(themeNow() === "dark" ? "light" : "dark")
        render()
      })
    })
    const form = document.getElementById("part-form")
    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault()
        const fd = new FormData(form)
        const text = [
          "Drop · сотрудничество / ҳамкорӣ",
          `${t("f_name")}: ${fd.get("name")}`,
          `${t("f_tg")}: ${fd.get("tg")}`,
          `${t("f_type")}: ${fd.get("type")}`,
          fd.get("msg") ? `${t("f_msg")}: ${fd.get("msg")}` : "",
        ].filter(Boolean).join("\n")
        window.open(`${TG_SUPPORT}?text=${encodeURIComponent(text)}`, "_blank")
        document.getElementById("part-ok")?.classList.add("show")
      })
    }
  }

  function render() {
    paintScene()
    $("header").innerHTML = header()
    $("app").innerHTML = page()
    $("footer").innerHTML = footer()
    const dock = $("dock")
    if (dock) dock.innerHTML = `<a class="btn btn-lg" href="${TG_APP}">${t("open")}</a>`
    titles()
    bind()
  }

  window.addEventListener("popstate", render)
  document.documentElement.lang = lang === "tj" ? "tg" : lang
  render()
})()
