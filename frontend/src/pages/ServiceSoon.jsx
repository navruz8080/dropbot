import { useTheme } from '../components/ThemeProvider'
import { useT } from '../i18n/LanguageContext'
import { AIR_TONES } from '../lib/airTones'
import { isAirTheme } from '../lib/theme'

export default function ServiceSoon({ titleKey }) {
  const { t } = useT()
  const { theme } = useTheme()
  const air = isAirTheme(theme)

  return (
    <div className="min-h-screen px-4 pt-3 pb-32" style={{ background: air ? 'transparent' : 'var(--tg-bg)' }}>
      <p className="home-hello-text">{t(titleKey)}</p>
      <div className={air ? 'air-menu mt-4' : 'card p-4 mt-4'}>
        <div className={air ? 'air-menu-row' : ''}>
          {air && <span className="air-bead" style={{ background: AIR_TONES.home.accent }} aria-hidden="true" />}
          <span className="text-sm leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{t('svc_soon')}</span>
        </div>
      </div>
    </div>
  )
}
