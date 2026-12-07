import { useEffect, useRef, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import useApi from '../hooks/useApi'
import { BootScreen } from './Loader'
import { useT } from '../i18n/LanguageContext'
import { REG_DONE_KEY } from '../lib/regDone'

/** Приветствие остаётся на экране, даже если профиль пришёл раньше. */
const BOOT_HOLD_MS = 2800

function justRegistered() {
  try {
    return sessionStorage.getItem(REG_DONE_KEY) === '1'
  } catch {
    return false
  }
}

export default function RegistrationGate({ children }) {
  const { t } = useT()
  const { pathname } = useLocation()
  const { data: user, loading, error, retry } = useApi('user/profile')
  const bootTimer = useRef(0)
  const [bootOn, setBootOn] = useState(false)
  const [bootGone, setBootGone] = useState(false)

  useEffect(() => {
    if (bootTimer.current || error || bootGone) return undefined
    if (!(loading && !user)) return undefined
    bootTimer.current = window.setTimeout(() => setBootGone(true), BOOT_HOLD_MS)
    setBootOn(true)
    return undefined
  }, [loading, user, error, bootGone])

  useEffect(() => () => window.clearTimeout(bootTimer.current), [])

  const allow =
    pathname.startsWith('/register') || pathname.startsWith('/admin') || pathname.startsWith('/privacy')

  const showBoot = !error && ((loading && !user) || (bootOn && !bootGone))
  if (showBoot) return <BootScreen />

  if (error && !user) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center px-6 gap-3" style={{ background: 'var(--tg-bg)' }}>
        <p className="text-sm text-center" style={{ color: 'var(--tg-hint)' }}>{error}</p>
        <button
          type="button"
          onClick={retry}
          className="framed px-4 py-2 rounded-xl text-sm font-semibold text-white"
          style={{ background: 'var(--brand-blue)' }}
        >
          {t('err_retry')}
        </button>
      </div>
    )
  }

  const registered = !!(user?.is_registered || justRegistered())

  if (user?.is_admin) return children
  if (!registered && !allow) return <Navigate to="/register" replace />
  if (registered && pathname.startsWith('/register')) return <Navigate to="/" replace />

  return children
}
