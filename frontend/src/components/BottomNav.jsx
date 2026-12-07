import { useEffect, useRef, useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { Package, Gift, User, Home, Megaphone, Heart, Store } from 'lucide-react'
import useTextInputFocus from '../hooks/useTextInputFocus'
import { hapticSelect } from '../lib/haptics'
import { useT } from '../i18n/LanguageContext'
import { useTheme } from './ThemeProvider'
import { SAFE_BOTTOM } from '../lib/telegramSafeArea'
import { useMotionLab } from '../motion/lab'
import { AIR_TONES } from '../lib/airTones'
import { isAirTheme, isAtelierTheme, isNightTheme } from '../lib/theme'
import { isServicePilot, serviceOf, rememberedService, rememberService } from '../lib/servicePilot'

const tabs = [
  { path: '/',         icon: Home,    key: 'nav_home',     ...AIR_TONES.home },
  { path: '/packages', icon: Package, key: 'nav_packages', ...AIR_TONES.packages },
  { path: '/bonuses',  icon: Gift,    key: 'nav_bonuses',  ...AIR_TONES.bonuses },
  { path: '/profile',  icon: User,    key: 'nav_profile',  ...AIR_TONES.profile },
]

const profileTab = { path: '/profile', icon: User, key: 'nav_profile', ...AIR_TONES.profile }

const CHINA_HOME = ['/china', '/address', '/shops', '/services', '/prohibited', '/reviews', '/about', '/support']

const chinaTabs = [
  {
    path: '/china',
    icon: Home,
    key: 'svc_china',
    ...AIR_TONES.home,
    on: (pathname) => CHINA_HOME.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)),
  },
  { path: '/packages', icon: Package, key: 'nav_packages', ...AIR_TONES.packages },
  { path: '/bonuses', icon: Gift, key: 'nav_bonuses', ...AIR_TONES.bonuses },
  profileTab,
]

const marketTabs = [
  {
    path: '/market',
    icon: Megaphone,
    key: 'mkt_shop',
    ...AIR_TONES.home,
    on: (pathname, search) => pathname === '/market' && !/[?&]view=(fav|mine)/.test(search),
  },
  {
    path: '/market?view=fav',
    icon: Heart,
    key: 'mkt_fav',
    ...AIR_TONES.bonuses,
    on: (pathname, search) => pathname === '/market' && /[?&]view=fav/.test(search),
  },
  {
    path: '/market?view=mine',
    icon: Store,
    key: 'mkt_mine',
    ...AIR_TONES.packages,
    on: (pathname, search) => pathname === '/market' && /[?&]view=mine/.test(search),
  },
]

const hubTabs = [profileTab]

function tabsFor(service) {
  if (service === 'china') return chinaTabs
  if (service === 'market') return marketTabs
  return hubTabs
}

function tabOn(pathname, path) {
  if (path === '/') return pathname === '/'
  if (path === '/profile') {
    return pathname === '/profile'
      || pathname.startsWith('/profile/')
      || pathname.startsWith('/settings')
      || pathname.startsWith('/privacy')
  }
  return pathname === path || pathname.startsWith(`${path}/`) || pathname.startsWith(path)
}

function isOn(pathname, search, tab) {
  if (tab.on) return tab.on(pathname, search)
  return tabOn(pathname, tab.path)
}

function AirDock({ tabs: items, pathname, search, t, paddingBottom, onOpen }) {
  const plateRef = useRef(null)
  const beadRef = useRef(null)
  const lab = useMotionLab()
  const dragging = useRef(false)
  const moved = useRef(false)
  const startX = useRef(0)
  const [drag, setDrag] = useState(null)

  const found = items.findIndex((tab) => isOn(pathname, search, tab))
  const activeIndex = found >= 0 ? found : 0
  const fraction = drag == null ? (activeIndex + 0.5) / items.length : drag
  const hoverIndex = drag == null
    ? activeIndex
    : Math.min(items.length - 1, Math.max(0, Math.floor(drag * items.length)))
  const tone = items[hoverIndex]
  const BeadIcon = tone.icon

  useEffect(() => {
    if (!lab || drag != null || !beadRef.current) return undefined
    let dead = false
    let anim
    import('animejs').then(({ animate }) => {
      if (dead || !beadRef.current) return
      anim = animate(beadRef.current, {
        scale: [0.35, 1],
        rotate: [-16, 0],
        duration: 560,
        ease: 'outBack',
      })
    })
    return () => {
      dead = true
      try { anim?.cancel() } catch (_) {}
    }
  }, [lab, tone.path, drag])

  const fractionFromEvent = (event) => {
    const rect = plateRef.current.getBoundingClientRect()
    const raw = (event.clientX - rect.left) / rect.width
    return Math.min(0.98, Math.max(0.02, raw))
  }

  const onPointerDown = (event) => {
    dragging.current = true
    moved.current = false
    startX.current = event.clientX
    plateRef.current?.setPointerCapture?.(event.pointerId)
  }
  const onPointerMove = (event) => {
    if (!dragging.current) return
    if (Math.abs(event.clientX - startX.current) > 8) moved.current = true
    if (moved.current) setDrag(fractionFromEvent(event))
  }
  const onPointerUp = (event) => {
    if (!dragging.current) return
    dragging.current = false
    if (!moved.current) {
      setDrag(null)
      return
    }
    const index = Math.min(items.length - 1, Math.max(0, Math.floor(fractionFromEvent(event) * items.length)))
    setDrag(null)
    onOpen(items[index].path)
  }

  return (
    <nav className="air-dock" style={{ paddingBottom }}>
      <div
        ref={plateRef}
        className={`air-dock-plate ${drag != null ? 'is-drag' : ''}`}
        style={{
          '--fx': String(fraction),
          '--accent': tone.accent,
          '--ink': tone.ink,
          gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))`,
        }}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
      >
        {found >= 0 && <div className="air-dock-glow" />}
        {found >= 0 && (
          <div className="air-dock-bead" key={drag != null ? 'drag' : tone.path}>
            <span ref={beadRef} className="flex">
              <BeadIcon size={22} strokeWidth={2.2} />
            </span>
          </div>
        )}
        {found >= 0 && <div className="air-dock-caption">{t(tone.key)}</div>}
        {items.map(({ path, icon: Icon }, index) => {
          return (
            <button
              key={path}
              type="button"
              className={`air-dock-btn ${found === index && drag == null ? 'on' : ''}`}
              onClick={() => { if (!moved.current) onOpen(path) }}
            >
              <Icon size={22} strokeWidth={1.8} />
            </button>
          )
        })}
      </div>
    </nav>
  )
}

export default function BottomNav() {
  const navigate = useNavigate()
  const { pathname, search } = useLocation()
  const inputFocus = useTextInputFocus()
  const { t } = useT()
  const { theme } = useTheme()
  const lab = useMotionLab()
  const [TabMark, setTabMark] = useState(null)
  useEffect(() => {
    if (!lab) return undefined
    let live = true
    import('motion/react').then((mod) => {
      if (live) setTabMark(() => mod.motion.span)
    })
    return () => { live = false }
  }, [lab])
  /* Прячем только по фокусу в поле. Высоту клавиатуры здесь не спрашиваем: она
     меняется и при свайпе по мини-аппу, из-за чего бар мигал на каждой прокрутке. */
  const hideBar = inputFocus
    || pathname.startsWith('/market/')
    || pathname.startsWith('/packages/add')
    || pathname.startsWith('/admin')
    || pathname.startsWith('/game')
    || pathname.startsWith('/register')
    || pathname.startsWith('/privacy')

  const pilot = isServicePilot()
  const direct = serviceOf(pathname)
  useEffect(() => {
    if (pilot && direct) rememberService(direct)
  }, [pilot, direct])

  if (hideBar) return null

  const shown = pilot ? tabsFor(direct || rememberedService()) : tabs

  if (isNightTheme(theme)) {
    const nightTabs = pilot && (direct || rememberedService()) === 'hub'
      ? [
          { path: '/', icon: Home, key: 'nav_home', on: (pathname) => pathname === '/' },
          profileTab,
        ]
      : shown
    return (
      <nav className="night-bar">
        {nightTabs.map((tab) => {
          const Icon = tab.icon
          const active = isOn(pathname, search, tab)
          return (
            <button
              key={tab.path}
              type="button"
              className={active ? 'on' : ''}
              onClick={() => { hapticSelect(); navigate(tab.path) }}
            >
              <Icon size={18} strokeWidth={1.75} />
              <span>{t(tab.key)}</span>
            </button>
          )
        })}
      </nav>
    )
  }

  if (isAtelierTheme(theme)) {
    const atelierTabs = pilot && (direct || rememberedService()) === 'hub'
      ? [
          { path: '/', icon: Home, key: 'nav_home', on: (pathname) => pathname === '/' },
          profileTab,
        ]
      : shown
    return (
      <nav className="atelier-bar" style={{ paddingBottom: SAFE_BOTTOM }}>
        {atelierTabs.map((tab) => {
          const Icon = tab.icon
          const active = isOn(pathname, search, tab)
          return (
            <button
              key={tab.path}
              type="button"
              className={active ? 'on' : ''}
              onClick={() => { hapticSelect(); navigate(tab.path) }}
            >
              <Icon size={16} strokeWidth={1.6} />
              <span>{t(tab.key)}</span>
            </button>
          )
        })}
      </nav>
    )
  }

  if (isAirTheme(theme)) {
    return (
      <AirDock
        tabs={shown}
        pathname={pathname}
        search={search}
        t={t}
        paddingBottom={SAFE_BOTTOM}
        onOpen={(path) => { hapticSelect(); navigate(path) }}
      />
    )
  }

  return (
    <nav className="tab-bar fixed bottom-0 left-0 right-0 z-40"
         style={{ paddingBottom: SAFE_BOTTOM }}>
      <div className="flex">
        {shown.map(({ path, icon: Icon, key }) => {
          const active = tabOn(pathname, path)
          return (
            <button key={path} onClick={() => { hapticSelect(); navigate(path) }}
              className="relative flex-1 flex flex-col items-center py-2 gap-0.5 transition-opacity active:opacity-60"
              style={{ color: active ? 'var(--brand-blue)' : 'var(--tg-hint)' }}>
              <Icon size={22} strokeWidth={active ? 2.5 : 1.8} />
              <span className="text-[11px] font-semibold leading-tight text-center px-0.5">{t(key)}</span>
              {lab && active && TabMark && (
                <TabMark
                  layoutId="drop-tab"
                  className="absolute bottom-1 h-0.5 rounded-full"
                  style={{ width: 22, left: 'calc(50% - 11px)', background: 'var(--brand-blue)' }}
                  transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
                />
              )}
            </button>
          )
        })}
      </div>
    </nav>
  )
}
