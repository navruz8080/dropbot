import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Star, MapPin, Headphones, Info, ShieldAlert, Wrench, ShoppingBag, Package,
  Store, Shield, Gift, Copy, Settings, LayoutGrid, Grid3x3,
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

const SWATCH = ['#C4552A', '#1F6B5A', '#C43B5A', '#2F5D9A', '#C4892A', '#5C4D8A', '#8C3A16', '#3E6B4F']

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

export function AtelierLayoutSwitch({ layout, onChange, t }) {
  const modes = [
    { id: 'cards', icon: LayoutGrid, key: 'home_menu_cards' },
    { id: 'grid', icon: Grid3x3, key: 'home_menu_grid' },
  ]
  return (
    <div className="atelier-view" role="group" aria-label={t('home_sections')}>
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

export function AtelierIndex({ items, cols = 2 }) {
  return (
    <LabStagger className={`atelier-index${cols === 3 ? ' is-3' : ''}`} step={36} shift={12}>
      {items.map((item) => {
        const Icon = item.icon
        return (
          <button
            key={item.key}
            type="button"
            data-lab=""
            className="atelier-row"
            onClick={item.onClick}
          >
            <span className="atelier-ico" style={{ background: item.color || '#C4552A' }} aria-hidden="true">
              <Icon size={18} strokeWidth={1.9} color="#FFF8EE" />
            </span>
            <span className="atelier-copy">
              <span className="atelier-title">{item.title}</span>
              {item.hint ? <span className="atelier-hint">{item.hint}</span> : null}
            </span>
          </button>
        )
      })}
    </LabStagger>
  )
}

export default function AtelierHome({ hideMarket = false }) {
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
  const cols = menuLayout === 'grid' ? 3 : 2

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
      <div className="atelier-screen">
        <SkeletonBox className="h-16 rounded-md" />
        <SkeletonBox className="h-36 mt-4 rounded-3xl" />
        <SkeletonBox className="h-28 mt-3 rounded-3xl" />
      </div>
    )
  }

  const slides = [
    {
      key: 'code',
      label: t('home_code'),
      node: (
        <div className="hero-slide atelier-slide is-ink">
          <div className="atelier-slide-top">
            <p>{t('home_code')}</p>
            <button type="button" onClick={copyCode} aria-label={t('addr_copy')}>
              <Copy size={16} />
            </button>
          </div>
          <p className="atelier-slide-code">{user?.user_code || t('home_code_empty')}</p>
        </div>
      ),
    },
    {
      key: 'socials',
      label: t('home_socials'),
      node: (
        <div className="hero-slide atelier-slide">
          <p className="atelier-slide-kicker">{t('home_socials')}</p>
          <HomeSocialLinks />
        </div>
      ),
    },
    {
      key: 'statuses',
      label: t('guide_title'),
      node: (
        <button type="button" className="hero-slide atelier-slide text-left" onClick={() => go('/support#statuses')}>
          <p className="atelier-slide-title">{t('guide_title')}</p>
          <p className="atelier-slide-sub">{t('guide_card')}</p>
          <span className="atelier-slide-go">{t('guide_open')}</span>
        </button>
      ),
    },
    ...(needWarehouse ? [{
      key: 'warehouse',
      label: t('onb_step_addr'),
      node: (
        <button type="button" className="hero-slide atelier-slide is-ink text-left" onClick={() => go('/address')}>
          <p className="atelier-slide-title">{t('onb_step_addr')}</p>
          <span className="atelier-slide-go is-light">{t('home_code_addr')}</span>
        </button>
      ),
    }] : []),
    ...(fxReady ? [{
      key: 'fx',
      label: t('home_fx_title'),
      node: (
        <div className="hero-slide atelier-slide">
          <p className="atelier-slide-kicker">{t('home_fx_title')}</p>
          <div className="atelier-slide-rates">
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
        <button type="button" className="hero-slide atelier-slide is-ink text-left" onClick={() => go('/packages', { filter: 'ready_for_pickup' })}>
          <p className="atelier-slide-title">{t('home_ready_title')}</p>
          <p className="atelier-slide-sub">{readyPvz ? t('home_ready_at', { pvz: readyPvz }) : t('home_ready_sub')}</p>
          <span className="atelier-slide-count">{ready.length}</span>
        </button>
      ),
    }] : []),
    {
      key: 'invite',
      label: t('home_invite_btn'),
      node: (
        <div className="hero-slide atelier-slide">
          <div>
            <p className="atelier-slide-title">{t('home_invite_title')}</p>
            {user ? <p className="atelier-slide-sub">{t('home_bonus_kg', { n: bonusKgLabel })}</p> : null}
          </div>
          <button type="button" className="atelier-slide-go" onClick={shareInvite}>{t('home_invite_btn')}</button>
        </div>
      ),
    },
    ...(pickup ? [{
      key: 'review',
      label: t('home_review_title'),
      node: (
        <div className="hero-slide atelier-slide">
          <div>
            <p className="atelier-slide-title">{t('home_review_title')}</p>
            <p className="atelier-slide-sub">{t('home_review_sub')}</p>
          </div>
          <button type="button" className="atelier-slide-go" onClick={() => setReviewOpen(true)}>{t('home_review_btn')}</button>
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
    { key: 'packages', title: t('home_my_packages'), icon: Package, onClick: () => go('/packages') },
    { key: 'address', title: t('tile_address'), icon: MapPin, onClick: () => go('/address') },
    ...(!hideMarket ? [{
      key: 'market',
      title: todayMkt > 0 ? t('home_mkt_today', { n: todayMkt }) : t('tile_market'),
      icon: ShoppingBag,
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
  ].map((item, index) => ({ ...item, color: SWATCH[index % SWATCH.length] }))

  const office = door?.presence ? doorTone(door.presence) : null

  return (
    <div className="atelier-screen">
      <header className="atelier-head">
        <h1>{name || t('svc_china')}</h1>
        <NotifyBell />
      </header>

      {door?.presence && (
        <div className="atelier-door">
          <p>
            <i className="atelier-door-dot" style={{ background: office.fg }} />
            {door.name}
          </p>
          <p>{t('door_now', { status: doorSentence(t, door, dateLocale, true) })}</p>
          {canWritePvz(door) && (
            <button type="button" onClick={() => openPvzChat(door)}>{t('door_write')}</button>
          )}
        </div>
      )}

      <HomeHeroCarousel slides={slides} />

      <div className="atelier-menu-head">
        <p className="atelier-lead">{t('home_sections')}</p>
        <AtelierLayoutSwitch
          layout={cols === 3 ? 'grid' : 'cards'}
          onChange={(id) => setMenuLayout(saveMenuLayout(id))}
          t={t}
        />
      </div>
      <AtelierIndex cols={cols} items={menu} />

      <ReviewSheet
        open={reviewOpen}
        onClose={() => setReviewOpen(false)}
        onSent={reloadReviewable}
      />
    </div>
  )
}
