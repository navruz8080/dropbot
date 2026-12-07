import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Star, MapPin, Headphones, Info, ShieldAlert, Wrench, ShoppingBag, Package,
  Store, Shield, Copy, Settings, List, Grid3x3, ChevronRight,
  Sun, CloudSun, Cloud, CloudFog, CloudDrizzle, CloudRain, CloudSnow, CloudLightning, Wind,
} from 'lucide-react'
import NotifyBell from '../components/NotifyBell'
import useApi from '../hooks/useApi'
import { SkeletonBox } from '../components/Skeleton'
import LabStagger from '../motion/LabStagger'
import HomeHeroCarousel from '../components/HomeHeroCarousel'
import HomeSocialLinks from '../components/HomeSocialLinks'
import { useToast } from '../components/ToastProvider'
import ReviewSheet from '../components/ReviewSheet'
import { useT } from '../i18n/LanguageContext'
import { hapticSelect, hapticTap } from '../lib/haptics'
import { copyText } from '../lib/copyText'
import { shareReferralLink } from '../lib/shareReferral'
import { readMenuLayout, saveMenuLayout } from '../lib/menuLayout'
import { canWritePvz, doorFromPackage, doorFromProfile, doorSentence, doorTone, openPvzChat } from '../lib/pvzDoor'

const LINKS = [
  { key: 'tile_shops', path: '/shops', icon: Store },
  { key: 'tile_services', path: '/services', icon: Wrench },
  { key: 'tile_prohibited', path: '/prohibited', icon: ShieldAlert },
  { key: 'tile_reviews', path: '/reviews', icon: Star },
  { key: 'tile_support', path: '/support', icon: Headphones },
  { key: 'tile_about', path: '/about', icon: Info },
]

const FX_ROWS = [
  { code: 'CNY', key: 'home_fx_cny' },
  { code: 'RUB', key: 'home_fx_rub' },
  { code: 'USD', key: 'home_fx_usd' },
]

const DOTS = ['#f5c451', '#3dd68c', '#6aa7ff', '#f072b6', '#b79bff', '#f0a05a', '#7ee0c8', '#ff8b6a']

const STEPS = [
  { key: 'onb_step_profile', path: '/settings', done: (user) => !!(user?.full_name && user?.phone_number) },
  { key: 'onb_step_pvz', path: '/settings', done: (user) => !!user?.pvz_id },
]

function formatRate(raw, locale) {
  const sep = (1.1).toLocaleString(locale).replace(/\d/g, '')
  return String(raw).replace('.', sep || '.')
}

function formatFxDate(iso, locale) {
  const [year, month, day] = String(iso || '').split('-').map(Number)
  if (!year || !month || !day) return ''
  return new Date(year, month - 1, day).toLocaleDateString(locale, { day: '2-digit', month: '2-digit' })
}

export function NightLayoutSwitch({ layout, onChange, t }) {
  const modes = [
    { id: 'cards', icon: List, key: 'home_menu_list' },
    { id: 'grid', icon: Grid3x3, key: 'home_menu_grid' },
  ]
  return (
    <div className="night-view" role="group" aria-label={t('home_sections')}>
      {modes.map(({ id, icon: Icon, key }) => (
        <button
          key={id}
          type="button"
          aria-label={t(key)}
          className={layout === id ? 'on' : ''}
          onClick={() => { if (layout !== id) { hapticSelect(); onChange(id) } }}
        >
          <Icon size={15} strokeWidth={layout === id ? 2.2 : 1.7} />
        </button>
      ))}
    </div>
  )
}

export function NightIndex({ items, cols = 1 }) {
  return (
    <LabStagger className={`night-list${cols === 3 ? ' is-3' : ''}`} step={8} shift={4} duration={240}>
      {items.map((item) => {
        const Icon = item.icon
        return (
          <button
            key={item.key}
            type="button"
            data-lab=""
            className="night-row"
            onClick={item.onClick}
          >
            <span className="night-mark" aria-hidden="true">
              <i style={{ background: item.color || DOTS[0] }} />
              <Icon size={18} strokeWidth={1.75} />
            </span>
            <span className="night-label">
              <b>{item.title}</b>
              {item.hint ? <small>{item.hint}</small> : null}
            </span>
            {item.badge ? <em className="night-badge">{item.badge}</em> : <ChevronRight className="night-chev" size={16} />}
          </button>
        )
      })}
    </LabStagger>
  )
}


const PLACES = [
  ['душанбе', 38.5598, 68.787],
  ['dushanbe', 38.5598, 68.787],
  ['худжанд', 40.2826, 69.6222],
  ['хуҷанд', 40.2826, 69.6222],
  ['khujand', 40.2826, 69.6222],
  ['спитамен', 40.124, 69.361],
  ['spitamen', 40.124, 69.361],
  ['бохтар', 37.836, 68.78],
  ['кулоб', 37.915, 69.784],
  ['куляб', 37.915, 69.784],
  ['турсунзода', 38.512, 68.231],
  ['гиссар', 38.525, 68.551],
  ['ҳисор', 38.525, 68.551],
  ['вахдат', 38.556, 69.013],
  ['истаравшан', 39.914, 69.003],
  ['пенджикент', 39.495, 67.61],
  ['хорог', 37.489, 71.553],
  ['нурек', 38.389, 69.322],
  ['канибадам', 40.294, 70.431],
  ['конибодом', 40.294, 70.431],
  ['исфара', 40.126, 70.625],
]

function placePoint(text) {
  const hay = String(text || '').toLowerCase()
  const hit = PLACES.find(([name]) => hay.includes(name))
  return hit ? { lat: hit[1], lon: hit[2] } : null
}

function weatherIcon(code, wind) {
  const n = Number(code)
  if (Number(wind) >= 11 && n < 50) return Wind
  if (n === 0) return Sun
  if (n === 1 || n === 2) return CloudSun
  if (n === 3) return Cloud
  if (n === 45 || n === 48) return CloudFog
  if ((n >= 51 && n <= 57) || n === 80) return CloudDrizzle
  if ((n >= 61 && n <= 67) || n === 81 || n === 82) return CloudRain
  if ((n >= 71 && n <= 77) || n === 85 || n === 86) return CloudSnow
  if (n >= 95) return CloudLightning
  return Cloud
}

async function loadWeather(place) {
  const spot = placePoint(place) || placePoint('Душанбе')
  const cacheKey = `drop_night_wx_${spot.lat.toFixed(2)}_${spot.lon.toFixed(2)}`
  try {
    const saved = JSON.parse(sessionStorage.getItem(cacheKey) || 'null')
    if (saved && Date.now() - saved.at < 20 * 60 * 1000) return saved
  } catch {
    /* кэш необязателен */
  }
  const url = `https://api.open-meteo.com/v1/forecast?latitude=${spot.lat}&longitude=${spot.lon}&current=temperature_2m,weather_code,wind_speed_10m&timezone=auto`
  const res = await fetch(url)
  if (!res.ok) return null
  const data = await res.json()
  const cur = data.current
  if (!cur || cur.temperature_2m == null) return null
  const row = {
    temp: Math.round(cur.temperature_2m),
    code: cur.weather_code,
    wind: cur.wind_speed_10m,
    at: Date.now(),
  }
  try { sessionStorage.setItem(cacheKey, JSON.stringify(row)) } catch { /* приватный режим */ }
  return row
}

export function NightWhen({ locale, place }) {
  const [weather, setWeather] = useState(null)
  const label = new Date().toLocaleDateString(locale || 'ru-RU', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
  useEffect(() => {
    let dead = false
    loadWeather(place).then((row) => { if (!dead && row) setWeather(row) }).catch(() => {})
    return () => { dead = true }
  }, [place])
  const Icon = weather ? weatherIcon(weather.code, weather.wind) : null
  const sunny = Icon === Sun || Icon === CloudSun
  return (
    <p className="night-kicker">
      <span>{label}</span>
      {Icon ? (
        <span className={'night-weather' + (sunny ? ' is-sun' : '')}>
          <Icon size={15} strokeWidth={1.75} />
          <b>{weather.temp}°</b>
        </span>
      ) : null}
    </p>
  )
}

export default function NightHome({ hideMarket = false }) {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { toast } = useToast()
  const [reviewOpen, setReviewOpen] = useState(false)
  const [menuLayout, setMenuLayout] = useState(readMenuLayout)

  const { data: user, loading } = useApi('user/profile')
  const { data: refs } = useApi('referrals/info')
  const { data: mkt } = useApi('market/whoami')
  const { data: packages } = useApi('packages/active')
  const { data: fx } = useApi('rates')
  const { data: reviewable, reload: reloadReviewable } = useApi('reviews/reviewable')

  const ready = (packages || []).filter((p) => p.status === 'READY_FOR_PICKUP')
  const door = doorFromProfile(user) || doorFromPackage(ready[0])
  const todayMkt = Number(mkt?.today_count || 0)
  const bonusKg = Number(user?.bonus_balance ?? 0)
  const bonusKgLabel = bonusKg.toLocaleString(dateLocale, { maximumFractionDigits: 2 })
  const fxMap = Object.fromEntries((fx?.rates || []).map((row) => [row.code, row.somoni]))
  const fxReady = FX_ROWS.every((row) => fxMap[row.code])
  const pickup = reviewable?.[0]
  const nextStep = user ? STEPS.find((step) => !step.done(user)) : null
  const needWarehouse = !!user && Number(user.packages_count || 0) === 0
  const readyPvz = ready.find((p) => p.pvz_name)?.pvz_name
  const name = (user?.full_name || '').trim().split(/\s+/)[0]
  const cols = menuLayout === 'grid' ? 3 : 1
  const activeN = (packages || []).length

  const go = (path, state) => {
    hapticTap()
    navigate(path, state ? { state } : undefined)
  }

  const copyCode = async () => {
    if (!user?.user_code) {
      go(user ? '/profile' : '/register')
      return
    }
    hapticTap()
    await copyText(user.user_code)
    toast(t('copied'))
  }

  const shareInvite = () => {
    const link = refs?.referral_link
    if (!link) {
      go('/bonuses')
      return
    }
    hapticTap()
    shareReferralLink(link, t('bonuses_share_text', { link }))
  }

  if (loading) {
    return (
      <div className="night-screen">
        <SkeletonBox className="h-20 rounded-2xl" />
        <SkeletonBox className="h-28 mt-4 rounded-2xl" />
        <SkeletonBox className="h-40 mt-3 rounded-2xl" />
      </div>
    )
  }

  const slides = [
    {
      key: 'code',
      label: t('home_code'),
      node: (
        <div className="hero-slide night-slide is-ink">
          <div className="night-slide-top">
            <p>{t('home_code')}</p>
            <button type="button" onClick={copyCode} aria-label={t('addr_copy')}>
              <Copy size={16} />
            </button>
          </div>
          <p className="night-slide-code">{user?.user_code || t('home_code_empty')}</p>
        </div>
      ),
    },
    {
      key: 'socials',
      label: t('home_socials'),
      node: (
        <div className="hero-slide night-slide">
          <p className="night-slide-kicker">{t('home_socials')}</p>
          <HomeSocialLinks />
        </div>
      ),
    },
    {
      key: 'statuses',
      label: t('guide_title'),
      node: (
        <button type="button" className="hero-slide night-slide text-left" onClick={() => go('/support#statuses')}>
          <p className="night-slide-title">{t('guide_title')}</p>
          <p className="night-slide-sub">{t('guide_card')}</p>
          <span className="night-slide-go">{t('guide_open')}</span>
        </button>
      ),
    },
    ...(needWarehouse ? [{
      key: 'warehouse',
      label: t('onb_step_addr'),
      node: (
        <button type="button" className="hero-slide night-slide is-ink text-left" onClick={() => go('/address')}>
          <p className="night-slide-title">{t('onb_step_addr')}</p>
          <span className="night-slide-go is-light">{t('home_code_addr')}</span>
        </button>
      ),
    }] : []),
    ...(fxReady ? [{
      key: 'fx',
      label: t('home_fx_title'),
      node: (
        <div className="hero-slide night-slide">
          <p className="night-slide-kicker">{t('home_fx_title')}</p>
          <div className="night-slide-rates">
            {FX_ROWS.map((row) => (
              <p key={row.code}>
                <em>1 {row.code}</em>
                <b>{formatRate(fxMap[row.code], dateLocale)}</b>
              </p>
            ))}
          </div>
          <small>{t('home_fx_src')}{fx?.date ? ` · ${formatFxDate(fx.date, dateLocale)}` : ''}</small>
        </div>
      ),
    }] : []),
    ...(ready.length > 0 ? [{
      key: 'ready',
      label: t('home_ready_title'),
      node: (
        <button type="button" className="hero-slide night-slide is-ink text-left" onClick={() => go('/packages', { filter: 'ready_for_pickup' })}>
          <p className="night-slide-title">{t('home_ready_title')}</p>
          <p className="night-slide-sub">{readyPvz ? t('home_ready_at', { pvz: readyPvz }) : t('home_ready_sub')}</p>
          <span className="night-slide-count">{ready.length}</span>
        </button>
      ),
    }] : []),
    {
      key: 'invite',
      label: t('home_invite_btn'),
      node: (
        <div className="hero-slide night-slide">
          <div>
            <p className="night-slide-title">{t('home_invite_title')}</p>
            {user ? <p className="night-slide-sub">{t('home_bonus_kg', { n: bonusKgLabel })}</p> : null}
          </div>
          <button type="button" className="night-slide-go" onClick={shareInvite}>{t('home_invite_btn')}</button>
        </div>
      ),
    },
    ...(pickup ? [{
      key: 'review',
      label: t('home_review_title'),
      node: (
        <div className="hero-slide night-slide">
          <div>
            <p className="night-slide-title">{t('home_review_title')}</p>
            <p className="night-slide-sub">{t('home_review_sub')}</p>
          </div>
          <button type="button" className="night-slide-go" onClick={() => setReviewOpen(true)}>{t('home_review_btn')}</button>
        </div>
      ),
    }] : []),
  ]

  const menu = [
    ...(user?.is_admin ? [{
      key: 'admin',
      title: t('tile_admin'),
      icon: Shield,
      onClick: () => go('/admin'),
    }] : []),
    {
      key: 'packages',
      title: t('home_my_packages'),
      icon: Package,
      badge: activeN > 0 ? String(activeN) : '',
      onClick: () => go('/packages'),
    },
    { key: 'address', title: t('tile_address'), icon: MapPin, onClick: () => go('/address') },
    ...(!hideMarket ? [{
      key: 'market',
      title: todayMkt > 0 ? t('home_mkt_today', { n: todayMkt }) : t('tile_market'),
      icon: ShoppingBag,
      badge: todayMkt > 0 ? String(todayMkt) : '',
      onClick: () => go('/market'),
    }] : []),
    ...(nextStep ? [{
      key: 'next',
      title: t(nextStep.key),
      icon: MapPin,
      onClick: () => go(nextStep.path),
    }] : []),
    ...LINKS.map((item) => ({
      key: item.path,
      title: t(item.key),
      icon: item.icon,
      onClick: () => go(item.path),
    })),
    { key: 'settings', title: t('settings_title'), icon: Settings, onClick: () => go('/settings') },
  ].map((item, index) => ({ ...item, color: DOTS[index % DOTS.length] }))

  const office = door?.presence ? doorTone(door.presence) : null

  return (
    <div className="night-screen">
      <header className="night-head">
        <div>
          <NightWhen locale={dateLocale} place={user?.pvz_address || user?.pvz_name} />
          <h1>{name ? `${t('home_hello')}, ${name}` : t('home_hello')}</h1>
        </div>
        <NotifyBell />
      </header>

      <div className="night-metrics">
        <button type="button" className="night-metric" onClick={() => go('/packages')}>
          <span>{t('home_my_packages')}</span>
          <strong>{activeN}</strong>
          <em className={ready.length ? 'up' : ''}>
            {ready.length ? t('home_ready_title') : t('nav_packages')}
          </em>
        </button>
        <button type="button" className="night-metric" onClick={() => go('/bonuses')}>
          <span>{t('nav_bonuses')}</span>
          <strong>{bonusKgLabel}</strong>
          <em className={bonusKg > 0 ? 'up' : ''}>{t('home_bonus_kg', { n: '' }).trim()}</em>
        </button>
      </div>

      {door?.presence && (
        <div className="night-door">
          <p>
            <i style={{ background: office.fg }} />
            {door.name}
          </p>
          <p>{t('door_now', { status: doorSentence(t, door, dateLocale, true) })}</p>
          {canWritePvz(door) && (
            <button type="button" onClick={() => openPvzChat(door)}>{t('door_write')}</button>
          )}
        </div>
      )}

      <HomeHeroCarousel slides={slides} />

      <div className="night-menu-head">
        <p className="night-section">{t('home_sections')}</p>
        <NightLayoutSwitch
          layout={cols === 3 ? 'grid' : 'cards'}
          onChange={(id) => setMenuLayout(saveMenuLayout(id))}
          t={t}
        />
      </div>
      <NightIndex cols={cols} items={menu} />

      <ReviewSheet
        open={reviewOpen}
        onClose={() => setReviewOpen(false)}
        onSent={reloadReviewable}
      />
    </div>
  )
}
