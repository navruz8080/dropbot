import PageHeader from '../components/PageHeader'
import { useT } from '../i18n/LanguageContext'

const INSTAGRAM_URL = 'https://www.instagram.com/droptjk/'

export default function Giveaway() {
  const { t } = useT()
  const openIg = () => {
    window.Telegram?.WebApp?.openLink?.(INSTAGRAM_URL)
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('give_title')} subtitle="Drop Logistics" />

      <div className="px-4 pt-6">
        <div className="card p-5 text-center">
          <p className="text-base font-semibold" style={{ color: 'var(--tg-text)' }}>
            {t('give_none')}
          </p>
          <p className="text-sm mt-3 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
            {t('give_text')}
          </p>
          <button
            type="button"
            onClick={openIg}
            className="mt-5 w-full py-3.5 rounded-2xl font-semibold text-sm flex items-center justify-center gap-2 text-white"
            style={{ background: 'linear-gradient(135deg, #f09433, #e6683c, #dc2743, #cc2366, #bc1888)' }}
          >
            <svg width={20} height={20} viewBox="0 0 24 24" aria-hidden fill="currentColor">
              <path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z" />
            </svg>
            {t('give_ig')}
          </button>
        </div>
      </div>
    </div>
  )
}
