import { Star } from 'lucide-react'

const LIME = '#D6FF4A'

function starColor(on) {
  return on ? LIME : 'var(--tg-hint)'
}

export function MarketStars({ value = 0, size = 14 }) {
  const filled = Math.round(Number(value) || 0)
  return (
    <span className="inline-flex items-center gap-0.5" aria-hidden="true">
      {[1, 2, 3, 4, 5].map((n) => (
        <Star key={n} size={size} fill={n <= filled ? LIME : 'none'} color={starColor(n <= filled)} strokeWidth={2} />
      ))}
    </span>
  )
}

export function StarPicker({ value, onChange }) {
  return (
    <div className="flex items-center gap-1">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          aria-label={String(n)}
          onClick={() => onChange(n)}
          className="p-1 active:opacity-70"
        >
          <Star size={28} fill={n <= value ? LIME : 'none'} color={starColor(n <= value)} strokeWidth={2} />
        </button>
      ))}
    </div>
  )
}
