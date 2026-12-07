import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import {
  Star, MapPin, Check, Copy,
  Headphones, Info, ShieldAlert, Wrench, ShoppingBag, Send, Shield, ChevronRight, PackageCheck,
  Store, List, LayoutGrid, Grid3x3, Settings, Package,
} from 'lucide-react'
import useApi from '../hooks/useApi'
import { SkeletonHome } from '../components/Skeleton'
import { useToast } from '../components/ToastProvider'
import ReviewSheet from '../components/ReviewSheet'
import { useT } from '../i18n/LanguageContext'
import { hapticSelect, hapticTap } from '../lib/haptics'
import { copyText } from '../lib/copyText'
import { shareReferralLink } from '../lib/shareReferral'
import { readMenuLayout, saveMenuLayout } from '../lib/menuLayout'
import { useTheme } from '../components/ThemeProvider'
import { isAirTheme, isAtelierTheme, isNightTheme } from '../lib/theme'
import AirHome from './AirHome'
import AtelierHome from './AtelierHome'
import NightHome from './NightHome'
import ServicesHome from './ServicesHome'
import { isServicePilot } from '../lib/servicePilot'
import NotifyBell from '../components/NotifyBell'
import PvzDoorCard from '../components/PvzDoorCard'
import HomeHeroCarousel from '../components/HomeHeroCarousel'
import LabStagger from '../motion/LabStagger'
import HomeSocialLinks from '../components/HomeSocialLinks'
import { doorFromPackage, doorFromProfile, doorSentence, doorTone } from '../lib/pvzDoor'

/* Скидки и профиль уже в нижней панели. Посылки ещё и в меню: человек ищет их с главной. */
const TILES = [
  { icon: Package,     key: 'home_my_packages', path: '/packages', color: '#FFB020' },
  { icon: MapPin,      key: 'tile_address',    path: '/address',   color: '#06b6d4' },
  { icon: Headphones,  key: 'tile_support',    path: '/support',   color: '#8b5cf6' },
  { icon: Store,       key: 'tile_shops',      path: '/shops',     color: '#e11d48' },
  { icon: ShoppingBag, key: 'tile_market',     path: '/market',    color: '#0ea5e9' },
  { icon: Wrench,      key: 'tile_services',   path: '/services',  color: '#f97316' },
  { icon: ShieldAlert, key: 'tile_prohibited', path: '/prohibited',color: '#ef4444' },
  { icon: Star,        key: 'tile_reviews',    path: '/reviews',   color: '#f59e0b' },
  { icon: Info,        key: 'tile_about',      path: '/about',     color: '#64748b' },
  { icon: Settings,    key: 'settings_title',  path: '/settings',  color: '#8B7CFF' },
]

function OnboardingStep({ n, label, done, doneLabel, onClick, last }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={done}
      className={`w-full flex items-center gap-3 px-3.5 py-2.5 text-left disabled:opacity-100 ${last ? '' : 'border-b'}`}
      style={{ borderColor: 'var(--border)' }}
    >
      <div
        className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 text-xs font-bold tabular-nums"
        style={done
          ? { background: '#10b981', color: '#fff' }
          : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)', border: '1px solid var(--border)' }}
      >
        {done ? <Check size={15} /> : n}
      </div>
      <span
        className={`flex-1 text-sm leading-snug ${done ? '' : 'font-medium'}`}
        style={{ color: done ? 'var(--tg-hint)' : 'var(--tg-text)' }}
      >
        {label}
      </span>
      {done
        ? <span className="flex-shrink-0 text-[11px] font-semibold" style={{ color: '#10b981' }}>{doneLabel}</span>
        : <ChevronRight size={16} className="flex-shrink-0" style={{ color: 'var(--tg-hint)' }} />}
    </button>
  )
}

const FX_ROWS = [
  { code: 'CNY', key: 'home_fx_cny', flag: '🇨🇳' },
  { code: 'RUB', key: 'home_fx_rub', flag: '🇷🇺' },
  { code: 'USD', key: 'home_fx_usd', flag: '🇺🇸' },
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

const VIEW_BTNS = [
  { id: 'list',  icon: List,       key: 'home_menu_list' },
  { id: 'cards', icon: LayoutGrid, key: 'home_menu_cards' },
  { id: 'grid',  icon: Grid3x3,    key: 'home_menu_grid' },
]

function MenuViewSwitch({ layout, onChange, t }) {
  return (
    <div
      className="flex items-center rounded-lg overflow-hidden flex-shrink-0"
      style={{ border: '1px solid var(--border)', background: 'var(--tg-secondary-bg)' }}
    >
      {VIEW_BTNS.map(({ id, icon: Icon, key }) => {
        const on = layout === id
        return (
          <button
            key={id}
            type="button"
            aria-label={t(key)}
            onClick={() => { if (!on) { hapticSelect(); onChange(id) } }}
            className="w-8 h-8 flex items-center justify-center"
            style={{
              background: on ? 'var(--tg-bg)' : 'transparent',
              color: on ? 'var(--brand-blue)' : 'var(--tg-hint)',
            }}
          >
            <Icon size={15} strokeWidth={on ? 2.4 : 1.8} />
          </button>
        )
      })}
    </div>
  )
}

function MenuRow({ icon: Icon, color, label, onClick, last }) {
  return (
    <button
      type="button"
      data-lab=""
      onClick={onClick}
      className={`w-full flex items-center gap-3 px-3.5 py-2.5 text-left active:opacity-70 ${last ? '' : 'border-b'}`}
      style={{ borderColor: 'var(--border)' }}
    >
      <div
        className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{ background: `${color}18` }}
      >
        <Icon size={20} color={color} strokeWidth={2} />
      </div>
      <span className="flex-1 text-[15px] font-medium leading-snug" style={{ color: 'var(--tg-text)' }}>
        {label}
      </span>
      <ChevronRight size={18} className="flex-shrink-0" style={{ color: 'var(--tg-hint)' }} />
    </button>
  )
}

function MenuCard({ icon: Icon, color, label, onClick }) {
  return (
    <button
      type="button"
      data-lab=""
      onClick={onClick}
      className="card p-4 text-left active:scale-[0.98] transition-transform"
    >
      <div
        className="w-11 h-11 rounded-xl flex items-center justify-center mb-3"
        style={{ background: `${color}18` }}
      >
        <Icon size={22} color={color} strokeWidth={2} />
      </div>
      <p className="text-sm font-semibold leading-snug" style={{ color: 'var(--tg-text)' }}>{label}</p>
    </button>
  )
}

function MenuCell({ icon: Icon, color, label, onClick }) {
  return (
    <button
      type="button"
      data-lab=""
      onClick={onClick}
      className="card px-1.5 py-3 flex flex-col items-center gap-1.5 active:opacity-75"
    >
      <div
        className="w-10 h-10 rounded-xl flex items-center justify-center"
        style={{ background: `${color}18` }}
      >
        <Icon size={20} color={color} strokeWidth={2} />
      </div>
      <span className="text-[11px] font-medium leading-tight text-center line-clamp-2 w-full" style={{ color: 'var(--tg-text)' }}>
        {label}
      </span>
    </button>
  )
}

function StandardHome({ hideMarket = false }) {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { toast } = useToast()
  const [menuLayout, setMenuLayout] = useState(readMenuLayout)
  const [reviewOpen, setReviewOpen] = useState(false)

  const setLayout = (id) => setMenuLayout(saveMenuLayout(id))
  const { data: home, loading, reload } = useApi('home')
  const user = home?.user
  const refs = home?.referrals
  const mkt = home?.market
  const packages = home?.packages
  const fx = home?.rates
  const reviewable = home?.reviewable
  const todayMkt = Number(mkt?.today_count || 0)

  /* Только «готов к выдаче»: на этом статусе посылку реально отдают в ПВЗ. */
  const ready = (packages || []).filter(p => p.status === 'READY_FOR_PICKUP')
  const readyPvz = ready.find(p => p.pvz_name)?.pvz_name
  const door = doorFromProfile(user) || doorFromPackage(ready[0])
  const readyDoor = doorFromPackage(ready[0]) || door

  const bonusKg = Number(user?.bonus_balance ?? 0)
  const bonusKgLabel = bonusKg.toLocaleString(dateLocale, {
    maximumFractionDigits: 2,
    minimumFractionDigits: 0,
  })

  const copyCode = async () => {
    if (!user?.user_code) return
    hapticTap()
    await copyText(user.user_code)
    toast(t('copied'))
  }

  const shareInvite = () => {
    const link = refs?.referral_link
    if (!link) {
      navigate('/bonuses')
      return
    }
    shareReferralLink(link, t('bonuses_share_text', { link }))
  }

  const menuItems = [
    ...(user?.is_admin ? [{ icon: Shield, key: 'tile_admin', path: '/admin', color: '#d97706' }] : []),
    ...TILES.filter((tile) => !(hideMarket && tile.key === 'tile_market')),
  ]

  /* Новичок не догадывается, что без своего кода в адресе посылка не доедет. */
  const steps = [
    { key: 'onb_step_profile', done: !!(user?.full_name && user?.phone_number), path: '/settings' },
    { key: 'onb_step_pvz', done: !!user?.pvz_id, path: '/settings' },
    { key: 'onb_step_addr', done: Number(user?.packages_count || 0) > 0, path: '/address' },
  ]
  const stepsDone = steps.filter(s => s.done).length
  const showOnboarding = !!user && stepsDone < steps.length

  const go = (path) => { hapticTap(); navigate(path) }

  const fxMap = Object.fromEntries((fx?.rates || []).map((row) => [row.code, row.somoni]))
  const fxReady = FX_ROWS.every((row) => fxMap[row.code])
  const pickup = reviewable?.[0]

  const openReview = () => setReviewOpen(true)

  if (loading) return <SkeletonHome />

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>

      <div className="px-4 pt-4 pb-3">
        <div className="home-hello">
          <p className="home-hello-text">{t('home_hello')}</p>
          <NotifyBell />
        </div>
        {door && (
          <div className="mb-3">
            <PvzDoorCard door={door} compact />
          </div>
        )}
        <HomeHeroCarousel
          slides={[
            {
              key: 'socials',
              label: t('home_socials'),
              node: (
                <div className="hero-slide px-4 py-3 flex flex-col justify-between" style={{ background: 'var(--card-bg)' }}>
                  <p className="social-slide-title">{t('home_socials')}</p>
                  <HomeSocialLinks />
                </div>
              ),
            },
            {
              key: 'code',
              label: t('home_code'),
              node: (
                <div className="hero-slide px-4 flex flex-col justify-center" style={{ background: 'var(--card-bg)' }}>
                  <p className="section-title">{t('home_code')}</p>
                  {user?.user_code ? (
                    <>
                      <div className="flex items-center justify-between gap-3 mt-1">
                        <p className="waybill-code font-mono text-3xl font-black tracking-widest" style={{ color: 'var(--tg-text)' }}>
                          {user.user_code}
                        </p>
                        <button
                          type="button"
                          onClick={copyCode}
                          className="icon-btn rounded-xl flex items-center justify-center flex-shrink-0"
                          aria-label={t('addr_copy')}
                        >
                          <Copy size={18} style={{ color: 'var(--brand-blue)' }} />
                        </button>
                      </div>
                      <button
                        type="button"
                        onClick={() => go('/address')}
                        className="mt-2 text-sm font-semibold text-left active:opacity-70"
                        style={{ color: 'var(--brand-blue)' }}
                      >
                        {t('home_code_addr')}
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      onClick={() => go(user ? '/profile' : '/register')}
                      className="mt-2 text-sm font-medium text-left active:opacity-70"
                      style={{ color: 'var(--tg-hint)' }}
                    >
                      {t('home_code_empty')}
                    </button>
                  )}
                </div>
              ),
            },
            {
              key: 'statuses',
              label: t('guide_title'),
              node: (
                <button
                  type="button"
                  onClick={() => go('/support#statuses')}
                  className="hero-slide px-4 py-3 flex flex-col justify-between text-left"
                  style={{ background: 'var(--card-bg)' }}
                >
                  <div>
                    <p className="status-slide-title">{t('guide_title')}</p>
                    <p className="status-slide-text">{t('guide_card')}</p>
                  </div>
                  <p className="status-slide-go">{t('guide_open')}</p>
                </button>
              ),
            },
            {
              key: 'invite',
              label: t('home_invite_btn'),
              node: (
                <div className="hero-slide hero-slide-fill banner-invite banner-paper px-4 py-3 flex flex-col justify-between text-white">
                  <div>
                    <p className="font-bold text-[15px] leading-snug">{t('home_invite_title')}</p>
                    {user && (
                      <div className="flex flex-wrap gap-1.5 mt-2">
                        <button
                          type="button"
                          onClick={() => navigate('/bonuses')}
                          className="banner-chip rounded-full px-2.5 py-1 text-[11px] font-semibold tabular-nums active:opacity-80"
                        >
                          {t('home_bonus_kg', { n: bonusKgLabel })}
                        </button>
                        <button
                          type="button"
                          onClick={() => navigate('/bonuses')}
                          className="banner-chip rounded-full px-2.5 py-1 text-[11px] font-semibold tabular-nums active:opacity-80"
                        >
                          {t('home_refs_n', { n: user.referral_count ?? 0 })}
                        </button>
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={shareInvite}
                    className="banner-btn w-full py-2.5 rounded-xl text-sm font-bold leading-tight flex items-center justify-center gap-2 active:opacity-85"
                  >
                    <Send size={15} className="flex-shrink-0" />
                    <span className="truncate">{t('home_invite_btn')}</span>
                  </button>
                </div>
              ),
            },
            ...(pickup ? [{
              key: 'review',
              label: t('home_review_title'),
              node: (
                <div
                  className="hero-slide hero-slide-fill banner-review banner-paper px-4 py-3 flex flex-col justify-between text-white"
                  style={{ background: 'var(--wash-review)' }}
                >
                  <div>
                    <p className="font-bold text-[15px] leading-snug">{t('home_review_title')}</p>
                    <p className="banner-sub text-xs mt-1 line-clamp-2 leading-snug">{t('home_review_sub')}</p>
                  </div>
                  <button
                    type="button"
                    onClick={openReview}
                    className="banner-btn w-full py-2.5 rounded-xl text-sm font-bold leading-tight active:opacity-85"
                  >
                    {t('home_review_btn')}
                  </button>
                </div>
              ),
            }] : []),
            ...(fxReady ? [{
              key: 'fx',
              label: t('home_fx_title'),
              node: (
                <div className="hero-slide px-4 py-3 flex flex-col justify-between" style={{ background: 'var(--card-bg)' }}>
                  <div className="flex items-center justify-between gap-2">
                    <p className="section-title mb-0">{t('home_fx_title')}</p>
                    <p className="text-[11px] font-medium flex-shrink-0" style={{ color: 'var(--tg-hint)' }}>
                      {t('home_fx_src')}{fx?.date ? ` · ${formatFxDate(fx.date, dateLocale)}` : ''}
                    </p>
                  </div>
                  {FX_ROWS.map((row) => (
                    <div key={row.code} className="flex items-center justify-between gap-3">
                      <span className="flex items-center gap-2 min-w-0">
                        <span className="text-lg leading-none" aria-hidden="true">{row.flag}</span>
                        <span className="text-sm font-bold tracking-wide" style={{ color: 'var(--tg-text)' }}>{row.code}</span>
                        <span className="text-sm truncate" style={{ color: 'var(--tg-hint)' }}>{t(row.key)}</span>
                      </span>
                      <span className="text-base font-black tabular-nums flex-shrink-0" style={{ color: 'var(--tg-text)' }}>
                        {formatRate(fxMap[row.code], dateLocale)}
                      </span>
                    </div>
                  ))}
                </div>
              ),
            }] : []),
            ...(ready.length > 0 ? [{
              key: 'ready',
              label: t('home_ready_title'),
              node: (
                <button
                  type="button"
                  onClick={() => { hapticTap(); navigate('/packages', { state: { filter: 'ready_for_pickup' } }) }}
                  className={`hero-slide hero-slide-fill banner-ready px-4 flex items-center gap-3 text-left text-white active:opacity-85 ${readyDoor && readyDoor.presence !== 'open' ? '' : 'banner-paper'}`}
                  style={{ background: readyDoor && readyDoor.presence !== 'open'
                    ? doorTone(readyDoor.presence).fg
                    : 'var(--wash-ready)' }}
                >
                  <div className="banner-icon w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0">
                    <PackageCheck size={22} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="font-bold text-[15px] leading-snug">{t('home_ready_title')}</p>
                    <p className="banner-sub text-xs mt-0.5 truncate">
                      {readyPvz ? t('home_ready_at', { pvz: readyPvz }) : t('home_ready_sub')}
                    </p>
                    {readyDoor && (
                      <p className="text-xs mt-1 font-semibold truncate">
                        {doorSentence(t, readyDoor, dateLocale, false)}
                      </p>
                    )}
                  </div>
                  <span
                    className="banner-count rounded-full min-w-[1.75rem] h-7 px-2 flex items-center justify-center text-sm font-black tabular-nums flex-shrink-0"
                  >
                    {ready.length}
                  </span>
                </button>
              ),
            }] : []),
          ]}
        />
      </div>

      {showOnboarding && (
        <div className="px-4 mb-3">
          <div className="card overflow-hidden">
            <div className="flex items-center justify-between px-3.5 pt-3 pb-2">
              <p className="section-title">{t('onb_title')}</p>
              <span className="text-[11px] font-semibold tabular-nums" style={{ color: 'var(--brand-blue)' }}>
                {t('onb_progress', { done: stepsDone, total: steps.length })}
              </span>
            </div>
            {steps.map((s, i) => (
              <OnboardingStep
                key={s.key}
                n={i + 1}
                label={t(s.key)}
                done={s.done}
                doneLabel={t('onb_done')}
                onClick={() => go(s.path)}
                last={i === steps.length - 1}
              />
            ))}
          </div>
        </div>
      )}

      {todayMkt > 0 && (
        <div className="px-4 mb-3">
          <button
            type="button"
            onClick={() => go('/market')}
            className="w-full rounded-xl px-3 py-2.5 flex items-center gap-2.5 text-left active:opacity-80"
            style={{ background: 'var(--note-bg)', border: '1px solid var(--note-line)' }}
          >
            <div
              className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
              style={{ background: 'var(--note-mark)' }}
            >
              <ShoppingBag size={16} color="#fff" />
            </div>
            <p className="flex-1 min-w-0 text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
              {t('home_mkt_today', { n: todayMkt })}
            </p>
            <ChevronRight size={16} className="flex-shrink-0" style={{ color: 'var(--tg-hint)' }} />
          </button>
        </div>
      )}

      <div className="px-4">
        <div className="flex items-center justify-between gap-3 mb-2">
          <p className="section-title mb-0">{t('home_sections')}</p>
          <MenuViewSwitch layout={menuLayout} onChange={setLayout} t={t} />
        </div>

        {menuLayout === 'list' && (
          <LabStagger className="card overflow-hidden" replay={menuLayout}>
            {menuItems.map((item, i) => (
              <MenuRow
                key={item.path}
                icon={item.icon}
                color={item.color}
                label={t(item.key)}
                onClick={() => go(item.path)}
                last={i === menuItems.length - 1}
              />
            ))}
          </LabStagger>
        )}

        {menuLayout === 'cards' && (
          <LabStagger className="grid grid-cols-2 gap-3" replay={menuLayout}>
            {menuItems.map((item) => (
              <MenuCard
                key={item.path}
                icon={item.icon}
                color={item.color}
                label={t(item.key)}
                onClick={() => go(item.path)}
              />
            ))}
          </LabStagger>
        )}

        {menuLayout === 'grid' && (
          <LabStagger className="grid grid-cols-3 gap-2" replay={menuLayout}>
            {menuItems.map((item) => (
              <MenuCell
                key={item.path}
                icon={item.icon}
                color={item.color}
                label={t(item.key)}
                onClick={() => go(item.path)}
              />
            ))}
          </LabStagger>
        )}
      </div>

      <ReviewSheet
        open={reviewOpen}
        onClose={() => setReviewOpen(false)}
        onSent={reload}
      />
    </div>
  )
}

export default function Home() {
  const { theme } = useTheme()
  const { pathname } = useLocation()
  const pilot = isServicePilot()
  const china = pathname === '/china'
  if (!pilot && china) return <Navigate to="/" replace />
  if (pilot && !china) return <ServicesHome />
  if (isNightTheme(theme)) return <NightHome hideMarket={china} />
  if (isAtelierTheme(theme)) return <AtelierHome hideMarket={china} />
  if (isAirTheme(theme)) return <AirHome hideMarket={china} />
  return <StandardHome hideMarket={china} />
}
