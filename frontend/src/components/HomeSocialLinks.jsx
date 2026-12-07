import { Globe } from 'lucide-react'
import { useT } from '../i18n/LanguageContext'
import { hapticTap } from '../lib/haptics'
import { SOCIALS, openExternal } from '../lib/socials'

function InstagramIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
      <path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z" />
    </svg>
  )
}

function TikTokIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
      <path d="M14.5 3c.4 2.4 1.8 4.1 4.1 4.5v2.6c-1.4 0-2.7-.4-4-1.2v6.7c0 3.4-2.7 6.1-6.2 6.1S2.2 19 2.2 15.6c0-3.3 2.6-6 5.9-6.1v2.7c-1.8.1-3.2 1.6-3.2 3.4 0 1.9 1.5 3.4 3.4 3.4s3.3-1.5 3.3-3.4V3h2.9z" />
    </svg>
  )
}

const ICONS = {
  ig: InstagramIcon,
  tt: TikTokIcon,
  site: Globe,
}

export default function HomeSocialLinks({ tone = 'card' }) {
  const { t } = useT()
  return (
    <div className={`social-row social-row-${tone}`}>
      {SOCIALS.map((item) => {
        const Icon = ICONS[item.key]
        return (
          <button
            key={item.key}
            type="button"
            className="social-link"
            onClick={() => {
              hapticTap()
              openExternal(item.url)
            }}
          >
            <Icon size={18} />
            <span>{t(item.labelKey)}</span>
          </button>
        )
      })}
    </div>
  )
}
