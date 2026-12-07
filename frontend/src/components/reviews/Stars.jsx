import { Star } from 'lucide-react'
import { STARS } from '../../lib/reviews'
import { useT } from '../../i18n/LanguageContext'
import './reviews.css'

/** Звёзды только для чтения. */
export function StarRow({ value = 0, size = 14 }) {
  const { t } = useT()
  const filled = Math.round(Number(value) || 0)
  return (
    <span className="rv-stars" role="img" aria-label={t('rev_star_n', { n: filled })}>
      {STARS.map((n) => (
        <Star
          key={n}
          size={size}
          strokeWidth={1.6}
          fill={n <= filled ? 'var(--star)' : 'none'}
          color={n <= filled ? 'var(--star)' : 'var(--star-off)'}
          aria-hidden="true"
        />
      ))}
    </span>
  )
}

/** Звёзды, на которые нажимают. */
export function StarPicker({ value = 0, onChange, size = 36, disabled = false }) {
  const { t } = useT()
  return (
    <div className="rv-picker" role="radiogroup" aria-label={t('rev_rating')}>
      {STARS.map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={n === value}
          aria-label={t('rev_star_n', { n })}
          disabled={disabled}
          onClick={() => onChange?.(n)}
          className={`rv-pick${n <= value ? ' is-on' : ''}`}
        >
          <Star
            size={size}
            strokeWidth={1.5}
            fill={n <= value ? 'var(--star)' : 'none'}
            color={n <= value ? 'var(--star)' : 'var(--star-off)'}
            aria-hidden="true"
          />
        </button>
      ))}
    </div>
  )
}
