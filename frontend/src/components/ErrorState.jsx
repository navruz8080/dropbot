import { WifiOff, RotateCw } from 'lucide-react'
import { useT } from '../i18n/LanguageContext'

export default function ErrorState({ onRetry, full = false }) {
  const { t } = useT()

  return (
    <div
      className={`flex flex-col items-center text-center px-6 ${full ? 'justify-center min-h-[60vh]' : 'py-14'}`}
    >
      <div
        className="w-14 h-14 rounded-2xl flex items-center justify-center mb-3"
        style={{ background: 'var(--tg-secondary-bg)' }}
      >
        <WifiOff size={26} style={{ color: 'var(--tg-hint)' }} />
      </div>
      <p className="font-semibold text-base" style={{ color: 'var(--tg-text)' }}>
        {t('err_load')}
      </p>
      <p className="text-sm mt-1 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
        {t('err_net_hint')}
      </p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 px-5 py-2.5 rounded-full text-sm font-semibold text-white flex items-center gap-2 active:opacity-85"
          style={{ background: 'var(--brand-blue)' }}
        >
          <RotateCw size={15} />
          {t('err_retry')}
        </button>
      )}
    </div>
  )
}
