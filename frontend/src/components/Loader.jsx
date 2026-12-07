import { useT } from '../i18n/LanguageContext'
import { useTheme } from './ThemeProvider'
import { isAirTheme } from '../lib/theme'
import BootRoute from './BootRoute'

function telegramFirstName() {
  const name = window.Telegram?.WebApp?.initDataUnsafe?.user?.first_name
  return String(name || '').trim()
}

export function BootScreen() {
  const { t } = useT()
  const { theme } = useTheme()
  const name = telegramFirstName()
  return (
    <div className="boot-screen">
      <p className="boot-kicker">Drop</p>
      <h1 className="boot-hello">{t('home_hello')}{name ? ',' : ''}</h1>
      {name ? <p className="boot-name">{name}</p> : null}
      {isAirTheme(theme) ? <BootRoute /> : <div className="boot-spin" />}
    </div>
  )
}

export default function Loader({ full = false }) {
  if (full) {
    return (
      <div className="fixed inset-0 flex items-center justify-center" style={{ background: 'var(--tg-bg)' }}>
        <div className="w-9 h-9 rounded-full border-4 border-t-transparent animate-spin"
             style={{ borderColor: 'var(--brand-blue)', borderTopColor: 'transparent' }} />
      </div>
    )
  }
  return (
    <div className="flex items-center justify-center py-12">
      <div className="w-8 h-8 rounded-full border-4 border-t-transparent animate-spin"
           style={{ borderColor: 'var(--brand-blue)', borderTopColor: 'transparent' }} />
    </div>
  )
}
