import { useEffect, useLayoutEffect } from 'react'
import useTelegramSafeArea from './hooks/useTelegramSafeArea'
import {
  BrowserRouter, Route, Navigate,
  useNavigate, useLocation, useNavigationType,
} from 'react-router-dom'
import TelegramBackButton from './components/TelegramBackButton'

import BottomNav from './components/BottomNav'
import MotionStage from './motion/MotionStage'
import { airToneForPath } from './lib/airTones'
import { isAirTheme } from './lib/theme'
import { useTheme } from './components/ThemeProvider'
import { scrollInputIntoViewIfNeeded, scheduleScrollInputIntoView } from './utils/scrollInputIntoView'
import Home        from './pages/Home'
import ServiceSoon from './pages/ServiceSoon'
import FoodPlaces from './pages/FoodPlaces'
import FoodMenu from './pages/FoodMenu'
import AdminFood from './pages/AdminFood'
import AdminFoodVenue from './pages/AdminFoodVenue'
import Notifications from './pages/Notifications'
import NotificationDetail from './pages/NotificationDetail'
import Packages    from './pages/Packages'
import PackageDetail from './pages/PackageDetail'
import AddPackage  from './pages/AddPackage'
import Bonuses     from './pages/Bonuses'
import Profile     from './pages/Profile'
import Settings    from './pages/Settings'
import Giveaway    from './pages/Giveaway'
import Reviews     from './pages/Reviews'
import WriteReview from './pages/WriteReview'
import Market      from './pages/Market'
import MarketAdd   from './pages/MarketAdd'
import MarketDetail from './pages/MarketDetail'
import MarketSeller from './pages/MarketSeller'
import Services    from './pages/Services'
import Shops       from './pages/Shops'
import Address     from './pages/Address'
import Support     from './pages/Support'
import About       from './pages/About'
import StatusGuide  from './pages/StatusGuide'
import Prohibited  from './pages/Prohibited'
import Game        from './pages/Game'
import AdminPackages from './pages/AdminPackages'
import AdminHome from './pages/AdminHome'
import AdminUsers from './pages/AdminUsers'
import AdminUser from './pages/AdminUser'
import AdminBoxes from './pages/AdminBoxes'
import AdminBox from './pages/AdminBox'
import AdminPvz from './pages/AdminPvz'
import AdminPvzAccept from './pages/AdminPvzAccept'
import AdminPvzSort from './pages/AdminPvzSort'
import AdminPvzIssue from './pages/AdminPvzIssue'
import AdminPvzPackages from './pages/AdminPvzPackages'
import AdminStats from './pages/AdminStats'
import AdminReferrals from './pages/AdminReferrals'
import AdminExports from './pages/AdminExports'
import AdminShipments from './pages/AdminShipments'
import AdminShipmentForm from './pages/AdminShipmentForm'
import AdminServices from './pages/AdminServices'
import AdminPartners from './pages/AdminPartners'
import AdminBroadcast from './pages/AdminBroadcast'
import AdminMarket from './pages/AdminMarket'
import AdminReviews from './pages/AdminReviews'
import Register from './pages/Register'
import Privacy from './pages/Privacy'
import RegistrationGate from './components/RegistrationGate'

function readStartParam() {
  try {
    const a = window.Telegram?.WebApp?.initDataUnsafe?.start_param
    if (a) return String(a)
  } catch {
    /* ignore */
  }
  try {
    const q = new URLSearchParams(window.location.search).get('tgWebAppStartParam')
    if (q) return q
  } catch {
    /* ignore */
  }
  try {
    const hash = (window.location.hash || '').replace(/^#/, '')
    const fromHash = new URLSearchParams(hash).get('tgWebAppStartParam')
    if (fromHash) return fromHash
  } catch {
    /* ignore */
  }
  return ''
}

const START_ROUTES = {
  packages: '/packages',
  pkg: '/packages',
  address: '/address',
  addr: '/address',
  services: '/services',
  svc: '/services',
  bonuses: '/bonuses',
  invite: '/bonuses',
  notifications: '/notifications',
  notes: '/notifications',
  adminreviews: '/admin/reviews',
}

function StartParamRedirect() {
  const navigate = useNavigate()
  useEffect(() => {
    const raw = readStartParam()
    if (!raw) return
    const key = `drop_start_${raw}`
    try {
      if (sessionStorage.getItem(key)) return
      sessionStorage.setItem(key, '1')
    } catch {
      /* ignore */
    }

    const mkt = String(raw).match(/^mkt(\d+)$/i)
    if (mkt) {
      navigate(`/market/${mkt[1]}`, { replace: true })
      return
    }
    /* Карточка «оцените выдачу» в чате → сразу форма (звёзды + текст), не лента. */
    const review = String(raw).match(/^review([1-5])?$/i)
    if (review) {
      navigate('/reviews/write', { replace: true, state: { review: Number(review[1] || 0) } })
      return
    }
    const path = START_ROUTES[String(raw).toLowerCase()]
    if (path) {
      navigate(path, { replace: true })
      return
    }
    try {
      const open = new URLSearchParams(window.location.search).get('open')
      if (open === 'notifications') navigate('/notifications', { replace: true })
    } catch {
      /* ignore */
    }
  }, [navigate])
  return null
}

/**
 * Новый раздел должен открываться сверху. Без этого экран наследовал прокрутку
 * предыдущего, а затем прыгал, когда браузер подрезал её под меньшую высоту.
 * useLayoutEffect — чтобы сдвиг случился до отрисовки и его не было видно.
 * На «назад» не трогаем: там браузер сам возвращает прежнюю позицию.
 */
function ScrollToTop() {
  const { pathname } = useLocation()
  const navType = useNavigationType()
  useLayoutEffect(() => {
    if (navType === 'POP') return
    window.scrollTo(0, 0)
  }, [pathname, navType])
  return null
}

function AirTone() {
  const { pathname } = useLocation()
  const { theme } = useTheme()
  useEffect(() => {
    const root = document.documentElement
    if (!isAirTheme(theme)) {
      delete root.dataset.air
      return undefined
    }
    root.dataset.air = airToneForPath(pathname)
    return () => { delete root.dataset.air }
  }, [pathname, theme])
  return null
}

export default function App() {
  useTelegramSafeArea()

  useEffect(() => {
    const tg = window.Telegram?.WebApp
    if (tg) {
      tg.ready()
      tg.expand()
    }
  }, [])

  useEffect(() => {
    const vv = window.visualViewport
    let scrollDebounce = null
    const onViewportChange = () => {
      clearTimeout(scrollDebounce)
      scrollDebounce = setTimeout(() => {
        const el = document.activeElement
        if (!el?.matches?.('input, textarea, select')) return
        if (el.closest('.modal-scroll')) return
        if (el.closest('[data-scanner-field]') || el.hasAttribute?.('data-scanner-field')) return
        scrollInputIntoViewIfNeeded(el)
      }, 120)
    }
    vv?.addEventListener('resize', onViewportChange)
    vv?.addEventListener('scroll', onViewportChange)

    const onFocusIn = (e) => {
      const t = e.target
      if (!t.matches?.('input, textarea, select')) return
      if (t.closest('.modal-scroll')) return
      if (t.closest('[data-scanner-field]') || t.hasAttribute?.('data-scanner-field')) return
      scheduleScrollInputIntoView(t)
    }
    document.addEventListener('focusin', onFocusIn, true)
    return () => {
      clearTimeout(scrollDebounce)
      vv?.removeEventListener('resize', onViewportChange)
      vv?.removeEventListener('scroll', onViewportChange)
      document.removeEventListener('focusin', onFocusIn, true)
    }
  }, [])

  return (
    <BrowserRouter>
      <div className="min-h-screen tg-bg" style={{ paddingTop: 'var(--app-safe-top, env(safe-area-inset-top, 0px))' }}>
        <AirTone />
        <StartParamRedirect />
        <ScrollToTop />
        <TelegramBackButton />
        <RegistrationGate>
        <MotionStage>
          <Route path="/register"      element={<Register />} />
          <Route path="/privacy"       element={<Privacy />} />
          <Route path="/"              element={<Home />} />
          <Route path="/china"         element={<Home />} />
          <Route path="/food"          element={<FoodPlaces />} />
          <Route path="/food/:venueId" element={<FoodMenu />} />
          <Route path="/bring"         element={<ServiceSoon titleKey="svc_bring" />} />
          <Route path="/book"          element={<ServiceSoon titleKey="svc_book" />} />
          <Route path="/master"        element={<ServiceSoon titleKey="svc_master" />} />
          <Route path="/notifications" element={<Notifications />} />
          <Route path="/notifications/:id" element={<NotificationDetail />} />
          <Route path="/packages"      element={<Packages />} />
          <Route path="/packages/add"  element={<AddPackage />} />
          <Route path="/packages/:id"  element={<PackageDetail />} />
          <Route path="/bonuses"       element={<Bonuses />} />
          <Route path="/profile"       element={<Profile />} />
          <Route path="/settings"      element={<Settings />} />
          <Route path="/giveaway"      element={<Giveaway />} />
          <Route path="/reviews"       element={<Reviews />} />
          <Route path="/reviews/write" element={<WriteReview />} />
          <Route path="/market"             element={<Market />} />
          <Route path="/market/add"         element={<MarketAdd />} />
          <Route path="/market/:id/edit"    element={<MarketAdd />} />
          <Route path="/market/seller/:id"  element={<MarketSeller />} />
          <Route path="/market/:id"         element={<MarketDetail />} />
          <Route path="/services"      element={<Services />} />
          <Route path="/shops"         element={<Shops />} />
          <Route path="/address"       element={<Address />} />
          <Route path="/support"       element={<Support />} />
          <Route path="/about"         element={<About />} />
          <Route path="/statuses"      element={<StatusGuide />} />
          <Route path="/prohibited"    element={<Prohibited />} />
          <Route path="/game"          element={<Game />} />
          <Route path="/admin" element={<AdminHome />} />
          <Route path="/admin/packages" element={<AdminPackages />} />
          <Route path="/admin/users" element={<AdminUsers />} />
          <Route path="/admin/users/:userId" element={<AdminUser />} />
          <Route path="/admin/boxes" element={<AdminBoxes />} />
          <Route path="/admin/boxes/:boxId" element={<AdminBox />} />
          <Route path="/admin/pvz" element={<AdminPvz />} />
          <Route path="/admin/pvz/accept" element={<AdminPvzAccept />} />
          <Route path="/admin/pvz/sort" element={<AdminPvzSort />} />
          <Route path="/admin/pvz/issue" element={<AdminPvzIssue />} />
          <Route path="/admin/pvz/packages" element={<AdminPvzPackages />} />
          <Route path="/admin/stats" element={<AdminStats />} />
          <Route path="/admin/referrals" element={<AdminReferrals />} />
          <Route path="/admin/exports" element={<AdminExports />} />
          <Route path="/admin/shipments" element={<AdminShipments />} />
          <Route path="/admin/shipments/new" element={<AdminShipmentForm />} />
          <Route path="/admin/shipments/:shipmentId" element={<AdminShipmentForm />} />
          <Route path="/admin/services" element={<AdminServices />} />
          <Route path="/admin/partners" element={<AdminPartners />} />
          <Route path="/admin/broadcast" element={<AdminBroadcast />} />
          <Route path="/admin/market" element={<AdminMarket />} />
          <Route path="/admin/reviews" element={<AdminReviews />} />
          <Route path="/admin/food" element={<AdminFood />} />
          <Route path="/admin/food/:venueId" element={<AdminFoodVenue />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </MotionStage>
        <BottomNav />
        </RegistrationGate>
      </div>
    </BrowserRouter>
  )
}
