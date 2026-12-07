import { Globe, Phone, Send, MapPin, Package, Shield } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import { useT } from '../i18n/LanguageContext'
import LabStagger from '../motion/LabStagger'

function InstagramIcon({ size = 18, color }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill={color}>
      <path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z" />
    </svg>
  )
}


function TikTokIcon({ size = 18, color }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill={color}>
      <path d="M14.5 3c.4 2.4 1.8 4.1 4.1 4.5v2.6c-1.4 0-2.7-.4-4-1.2v6.7c0 3.4-2.7 6.1-6.2 6.1S2.2 19 2.2 15.6c0-3.3 2.6-6 5.9-6.1v2.7c-1.8.1-3.2 1.6-3.2 3.4 0 1.9 1.5 3.4 3.4 3.4s3.3-1.5 3.3-3.4V3h2.9z" />
    </svg>
  )
}

export default function About() {
  const { t } = useT()
  const navigate = useNavigate()
  const links = [
    { icon: Send, label: t('about_tg'), url: 'https://t.me/dropcargo', color: '#2aabee' },
    { icon: Globe, label: t('about_site'), url: 'https://www.dropwork.work', color: '#2B5CE6' },
    { icon: InstagramIcon, label: t('about_ig'), url: 'https://www.instagram.com/droptjk/', color: '#E4405F' },
    { icon: TikTokIcon, label: t('home_tiktok'), url: 'https://www.tiktok.com/@droptjk', color: '#FE2C55' },
    { icon: Phone, label: t('about_phone'), url: 'tel:+992000000000', color: '#10b981' },
    { icon: MapPin, label: t('about_addr'), url: 'https://maps.app.goo.gl/2JbG699CVKy65iHq6', color: '#ef4444' },
    { icon: MapPin, label: t('about_addr_sp'), url: 'https://maps.app.goo.gl/4cTmg3M3qdyCS4vCA', color: '#ef4444' },
  ]

  const open = (url) => {
    if (url.startsWith('tel:')) { window.location.href = url; return }
    window.Telegram?.WebApp?.openLink?.(url)
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('about_title')} />

      <LabStagger className="px-4 flex flex-col gap-4">
        <div data-lab="" className="card p-6 flex flex-col items-center text-center">
          <div className="about-mark w-16 h-16 rounded-2xl flex items-center justify-center mb-3"
               style={{ background: 'var(--brand-blue)' }}>
            <Package size={32} color="var(--tg-btn-text)" />
          </div>
          <h2 className="text-xl font-black gradient-text">Drop Logistics</h2>
          <p className="text-sm mt-2" style={{ color: 'var(--tg-hint)' }}>
            {t('about_tag')}
          </p>
        </div>

        <div data-lab="" className="card p-4">
          <p className="text-sm leading-relaxed" style={{ color: 'var(--tg-text)' }}>
            {t('about_text')}
          </p>
        </div>

        <div className="card overflow-hidden air-split">
          {links.map(({ icon: Icon, label, url, color }, i) => (
            <button key={url} data-lab="" onClick={() => open(url)}
              className={`air-row w-full flex items-center gap-3 px-4 py-3.5 text-left active:opacity-70
                ${i < links.length - 1 ? 'theme-border border-b' : ''}`}>
              <div className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
                   style={{ background: color + '20' }}>
                <Icon size={18} color={color} />
              </div>
              <span className="text-sm font-medium" style={{ color: 'var(--tg-text)' }}>{label}</span>
            </button>
          ))}
        </div>

        <button
          type="button"
          data-lab=""
          onClick={() => navigate('/privacy')}
          className="card p-4 flex items-center gap-3 text-left w-full active:opacity-75"
        >
          <div className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
               style={{ background: 'var(--brand-blue)20' }}>
            <Shield size={18} style={{ color: 'var(--brand-blue)' }} />
          </div>
          <span className="text-sm font-medium" style={{ color: 'var(--tg-text)' }}>
            {t('privacy_title')}
          </span>
        </button>
      </LabStagger>
    </div>
  )
}
