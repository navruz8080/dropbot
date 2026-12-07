import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Star, MapPin, Headphones, Info, ShieldAlert, Wrench, ShoppingBag, Package,
  Store, Shield, Gift, Copy, List, LayoutGrid, Grid3x3, Settings,
} from 'lucide-react'
import NotifyBell from '../components/NotifyBell'
import useApi from '../hooks/useApi'
import { SkeletonBox } from '../components/Skeleton'
import HomeHeroCarousel from '../components/HomeHeroCarousel'
import LabStagger from '../motion/LabStagger'
import HomeSocialLinks from '../components/HomeSocialLinks'
import { useToast } from '../components/ToastProvider'
import ReviewSheet from '../components/ReviewSheet'
import { useT } from '../i18n/LanguageContext'
import { hapticSelect, hapticTap } from '../lib/haptics'
import { readMenuLayout, saveMenuLayout } from '../lib/menuLayout'
import { copyText } from '../lib/copyText'
import { shareReferralLink } from '../lib/shareReferral'
import { canWritePvz, doorFromPackage, doorFromProfile, doorSentence, doorTone, openPvzChat } from '../lib/pvzDoor'
import { AIR_BEADS, AIR_TONES } from '../lib/airTones'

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

const STEPS = [
  { key: 'onb_step_profile', path: '/settings', done: (user) => !!(user?.full_name && user?.phone_number) },
  { key: 'onb_step_pvz', path: '/settings', done: (user) => !!user?.pvz_id },
]

/** Карточка адреса склада. Не из четырёх бусин: это отдельное действие в карусели. */
const WAREHOUSE_SLIDE = '#FF8C69'

function formatRate(raw, locale) {
  const sep = (1.1).toLocaleString(locale).replace(/\d/g, '')
  return String(raw).replace('.', sep || '.')
}

function formatFxDate(iso, locale) {
  const [year, month, day] = String(iso || '').split('-').map(Number)
  if (!year || !month || !day) return ''
  return new Date(year, month - 1, day).toLocaleDateString(locale, { day: '2-digit', month: '2-digit' })
}

function RateFlag({ code }) {
  if (code === 'CNY') {
    return (
      <svg className="air-flag" viewBox="0 0 32 32" aria-hidden="true">
        <circle cx="16" cy="16" r="16" fill="#DE2910" />
        <polygon fill="#FFDE00" points="10,6.2 11.3,10.1 15.4,10.1 12.1,12.5 13.3,16.4 10,14 6.7,16.4 7.9,12.5 4.6,10.1 8.7,10.1" />
      </svg>
    )
  }
  if (code === 'RUB') {
    return (
      <svg className="air-flag" viewBox="0 0 32 32" aria-hidden="true">
        <defs>
          <clipPath id="air-flag-rub">
            <circle cx="16" cy="16" r="16" />
          </clipPath>
        </defs>
        <g clipPath="url(#air-flag-rub)">
          <rect width="32" height="10.67" fill="#FFFFFF" />
          <rect y="10.67" width="32" height="10.66" fill="#0039A6" />
          <rect y="21.33" width="32" height="10.67" fill="#D52B1E" />
        </g>
      </svg>
    )
  }
  return (
    <svg className="air-flag" viewBox="0 0 32 32" aria-hidden="true">
      <defs>
        <clipPath id="air-flag-usd">
          <circle cx="16" cy="16" r="16" />
        </clipPath>
      </defs>
      <g clipPath="url(#air-flag-usd)">
        <rect width="32" height="32" fill="#B22234" />
        <rect y="2.46" width="32" height="2.46" fill="#FFFFFF" />
        <rect y="7.38" width="32" height="2.46" fill="#FFFFFF" />
        <rect y="12.3" width="32" height="2.46" fill="#FFFFFF" />
        <rect y="17.22" width="32" height="2.46" fill="#FFFFFF" />
        <rect y="22.14" width="32" height="2.46" fill="#FFFFFF" />
        <rect y="27.06" width="32" height="2.46" fill="#FFFFFF" />
        <rect width="14" height="17.2" fill="#3C3B6E" />
      </g>
    </svg>
  )
}

function Bead({ icon: Icon, color, large = false }) {
  return (
    <span className={large ? 'air-bead air-bead-lg' : 'air-bead'} style={{ background: color }} aria-hidden="true">
      <Icon size={large ? 28 : 18} strokeWidth={2.2} color={AIR_TONES.home.ink} />
    </span>
  )
}

export default function AirHome({ hideMarket = false }) {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { toast } = useToast()
  const [menuLayout, setMenuLayout] = useState(readMenuLayout)
  const [reviewOpen, setReviewOpen] = useState(false)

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
      <div className="min-h-screen px-4 pt-4 pb-24" style={{ background: 'var(--tg-bg)' }}>
        <SkeletonBox className="h-16 rounded-3xl" />
        <SkeletonBox className="h-36 mt-3 rounded-3xl" />
        <div className="grid grid-cols-2 gap-3 mt-3">
          <SkeletonBox className="h-28 rounded-3xl" />
          <SkeletonBox className="h-28 rounded-3xl" />
        </div>
      </div>
    )
  }

  const menu = [
    ...(user?.is_admin ? [{
      key: 'admin',
      label: t('tile_admin'),
      icon: Shield,
      color: AIR_TONES.profile.accent,
      onClick: () => go('/admin'),
    }] : []),
    {
      key: 'packages',
      label: t('home_my_packages'),
      icon: Package,
      color: AIR_TONES.packages.accent,
      onClick: () => go('/packages'),
    },
    {
      key: 'address',
      label: t('tile_address'),
      icon: MapPin,
      color: AIR_TONES.profile.accent,
      onClick: () => go('/address'),
    },
    ...(!hideMarket ? [{
      key: 'market',
      label: todayMkt > 0 ? t('home_mkt_today', { n: todayMkt }) : t('tile_market'),
      icon: ShoppingBag,
      color: AIR_TONES.packages.accent,
      onClick: () => go('/market'),
    }] : []),
    ...(nextStep ? [{
      key: 'next',
      label: t(nextStep.key),
      icon: MapPin,
      color: AIR_TONES.home.accent,
      onClick: () => go(nextStep.path),
    }] : []),
    ...LINKS.map((item, index) => ({
      key: item.path,
      label: t(item.key),
      icon: item.icon,
      color: AIR_BEADS[index % AIR_BEADS.length],
      onClick: () => go(item.path),
    })),
    {
      key: 'settings',
      label: t('settings_title'),
      icon: Settings,
      color: AIR_TONES.profile.accent,
      onClick: () => go('/settings'),
    },
  ]

  const setLayout = (id) => {
    setMenuLayout(saveMenuLayout(id))
  }

  const readyPvz = ready.find((p) => p.pvz_name)?.pvz_name
  const openReview = () => setReviewOpen(true)
  const slides = [
    {
      key: 'socials',
      label: t('home_socials'),
      node: (
        <div className="hero-slide air-slide air-slide-dark">
          <p className="air-slide-title social-slide-title">{t('home_socials')}</p>
          <HomeSocialLinks tone="air" />
        </div>
      ),
    },
    {
      key: 'code',
      label: t('home_code'),
      node: (
        <div className="hero-slide air-slide" style={{ background: AIR_TONES.home.accent }}>
          <div className="flex items-center justify-between gap-3">
            <p className="air-slide-kicker">{t('home_code')}</p>
            <button type="button" className="air-slide-icon" onClick={copyCode} aria-label={t('addr_copy')}>
              <Copy size={16} />
            </button>
          </div>
          <p className="air-slide-code">{user?.user_code || t('home_code_empty')}</p>
        </div>
      ),
    },
    {
      key: 'statuses',
      label: t('guide_title'),
      node: (
        <button
          type="button"
          className="hero-slide air-slide text-left"
          style={{ background: AIR_TONES.profile.accent }}
          onClick={() => go('/support#statuses')}
        >
          <div>
            <p className="air-slide-title status-slide-title">{t('guide_title')}</p>
            <p className="air-slide-sub status-slide-text">{t('guide_card')}</p>
          </div>
          <span className="air-slide-go">{t('guide_open')}</span>
        </button>
      ),
    },
    ...(needWarehouse ? [{
      key: 'warehouse',
      label: t('onb_step_addr'),
      node: (
        <div className="hero-slide air-slide" style={{ background: WAREHOUSE_SLIDE }}>
          <p className="air-slide-title">{t('onb_step_addr')}</p>
          <button type="button" className="air-slide-go" onClick={() => go('/address')}>
            <MapPin size={15} />
            <span>{t('home_code_addr')}</span>
          </button>
        </div>
      ),
    }] : []),
    ...(fxReady ? [{
      key: 'fx',
      label: t('home_fx_title'),
      node: (
        <div className="hero-slide air-slide air-slide-dark">
          <div className="air-slide-rates">
            {FX_ROWS.map((row) => (
              <div key={row.code} className="air-fx">
                <p className="air-fx-code">1 {row.code}</p>
                <RateFlag code={row.code} />
                <p className="air-fx-value">{formatRate(fxMap[row.code], dateLocale)} TJS</p>
              </div>
            ))}
          </div>
          <p className="air-slide-meta air-fx-src">
            {t('home_fx_src')}{fx?.date ? ` · ${formatFxDate(fx.date, dateLocale)}` : ''}
          </p>
        </div>
      ),
    }] : []),
    ...(ready.length > 0 ? [{
      key: 'ready',
      label: t('home_ready_title'),
      node: (
        <button
          type="button"
          className="hero-slide air-slide"
          style={{ background: AIR_TONES.packages.accent }}
          onClick={() => go('/packages', { filter: 'ready_for_pickup' })}
        >
          <p className="air-slide-title">{t('home_ready_title')}</p>
          <p className="air-slide-sub">
            {readyPvz ? t('home_ready_at', { pvz: readyPvz }) : t('home_ready_sub')}
          </p>
          <span className="air-slide-count">{ready.length}</span>
        </button>
      ),
    }] : []),
    {
      key: 'invite',
      label: t('home_invite_btn'),
      node: (
        <div className="hero-slide air-slide" style={{ background: AIR_TONES.bonuses.accent }}>
          <div>
            <p className="air-slide-title">{t('home_invite_title')}</p>
            {user ? <p className="air-slide-sub">{t('home_bonus_kg', { n: bonusKgLabel })}</p> : null}
          </div>
          <button type="button" className="air-slide-go" onClick={shareInvite}>
            <Gift size={15} />
            <span>{t('home_invite_btn')}</span>
          </button>
        </div>
      ),
    },
    ...(pickup ? [{
      key: 'review',
      label: t('home_review_title'),
      node: (
        <div className="hero-slide air-slide" style={{ background: AIR_TONES.profile.accent }}>
          <div>
            <p className="air-slide-title">{t('home_review_title')}</p>
            <p className="air-slide-sub">{t('home_review_sub')}</p>
          </div>
          <button type="button" className="air-slide-go" onClick={openReview}>
            <Star size={15} />
            <span>{t('home_review_btn')}</span>
          </button>
        </div>
      ),
    }] : []),
  ]

  return (
    <div className="min-h-screen px-4 pt-3 pb-32" style={{ background: 'transparent' }}>
      <div className="home-hello">
        <p className="home-hello-text">{t('home_hello')}</p>
        <NotifyBell />
      </div>
      {door?.presence && (
        <div className="air-office">
          <div className="air-office-top">
            <span className="air-dot" style={{ background: doorTone(door.presence).fg }} />
            <p className="air-office-name">{door.name}</p>
          </div>
          <p className="air-office-status">
            {t('door_now', { status: doorSentence(t, door, dateLocale, true) })}
          </p>
          {canWritePvz(door) && (
            <button
              type="button"
              className="air-office-write"
              onClick={() => openPvzChat(door)}
            >
              {t('door_write')}
            </button>
          )}
        </div>
      )}

      <LabStagger className="air-carousel" replay="hero">
        <div data-lab="">
          <HomeHeroCarousel slides={slides} />
        </div>
      </LabStagger>

      <div className="air-menu-head">
        <p className="air-block-title">{t('home_sections')}</p>
        <div className="air-view" role="group" aria-label={t('home_sections')}>
          {[
            { id: 'list', icon: List, key: 'home_menu_list' },
            { id: 'cards', icon: LayoutGrid, key: 'home_menu_cards' },
            { id: 'grid', icon: Grid3x3, key: 'home_menu_grid' },
          ].map(({ id, icon: Icon, key }) => (
            <button
              key={id}
              type="button"
              aria-label={t(key)}
              className={menuLayout === id ? 'on' : ''}
              onClick={() => { if (menuLayout !== id) { hapticSelect(); setLayout(id) } }}
            >
              <Icon size={15} strokeWidth={menuLayout === id ? 2.4 : 1.8} />
            </button>
          ))}
        </div>
      </div>

      {menuLayout === 'list' && (
        <LabStagger className="air-menu" replay={menuLayout}>
          {menu.map((item) => (
            <button key={item.key} type="button" data-lab="" className="air-menu-row" onClick={item.onClick}>
              <Bead icon={item.icon} color={item.color} />
              <span>{item.label}</span>
            </button>
          ))}
        </LabStagger>
      )}
      {menuLayout === 'cards' && (
        <LabStagger className="air-menu-cards" replay={menuLayout}>
          {menu.map((item) => (
            <button key={item.key} type="button" data-lab="" className="air-menu-card" onClick={item.onClick}>
              <Bead icon={item.icon} color={item.color} />
              <span>{item.label}</span>
            </button>
          ))}
        </LabStagger>
      )}
      {menuLayout === 'grid' && (
        <LabStagger className="air-menu-grid" replay={menuLayout}>
          {menu.map((item) => (
            <button key={item.key} type="button" data-lab="" className="air-menu-cell" onClick={item.onClick}>
              <Bead icon={item.icon} color={item.color} large />
              <span>{item.label}</span>
            </button>
          ))}
        </LabStagger>
      )}

      <ReviewSheet
        open={reviewOpen}
        onClose={() => setReviewOpen(false)}
        onSent={reloadReviewable}
      />
    </div>
  )
}
