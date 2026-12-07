import { Heart, ShoppingBag, Star } from 'lucide-react'
import { mediaUrl } from '../lib/api'
import { formatPrice, listingPlace } from '../lib/market'
import { useT } from '../i18n/LanguageContext'

export default function MarketCard({ item, onClick, onFavorite, showStatus }) {
  const { t, dateLocale } = useT()
  const photo = item.photos?.[0]
  const place = listingPlace(item, t)
  return (
    <button
      type="button"
      data-lab=""
      onClick={onClick}
      className="card overflow-hidden text-left active:opacity-80 flex flex-col"
    >
      <div
        className="relative w-full aspect-square flex items-center justify-center overflow-hidden"
        style={{ background: 'var(--tg-secondary-bg)' }}
      >
        {photo
          ? <img src={mediaUrl(photo)} alt={item.title} className="w-full h-full object-cover" loading="lazy" />
          : <ShoppingBag size={32} style={{ color: 'var(--tg-hint)' }} />}
        {item.condition && item.status !== 'sold' && (
          <span
            className="absolute bottom-2 left-2 px-2 py-0.5 rounded-full text-[10px] font-semibold"
            style={{
              background: item.condition === 'new' ? '#D6FF4A' : 'rgba(16,13,22,0.72)',
              color: item.condition === 'new' ? '#16131C' : '#F6F3FB',
            }}
          >
            {t(`mkt_cond_${item.condition}`)}
          </span>
        )}
        {item.status === 'sold' && (
          <span
            className="absolute inset-0 flex items-center justify-center text-sm font-bold"
            style={{ background: 'rgba(16,13,22,0.55)', color: '#F6F3FB' }}
          >
            {t('mkt_sold')}
          </span>
        )}
        {onFavorite && item.status !== 'sold' && (
          <span
            role="button"
            tabIndex={0}
            onClick={(e) => { e.stopPropagation(); onFavorite(item) }}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.stopPropagation(); onFavorite(item) } }}
            className="absolute top-2 right-2 w-8 h-8 rounded-full flex items-center justify-center"
            style={{ background: 'rgba(16,13,22,0.55)' }}
          >
            <Heart
              size={16}
              fill={item.favorited ? '#D6FF4A' : 'none'}
              color="#D6FF4A"
              strokeWidth={2}
            />
          </span>
        )}
      </div>
      <div className="p-3 flex flex-col gap-1">
        <p className="text-sm leading-snug line-clamp-2" style={{ color: 'var(--tg-text)', fontWeight: 500 }}>
          {item.title}
        </p>
        <p className="text-base font-bold" style={{ color: 'var(--air-accent, var(--brand-blue))', letterSpacing: '-0.03em' }}>
          {formatPrice(item.price, item.currency, t, dateLocale)}
        </p>
        <p className="text-[11px] truncate flex items-center gap-1" style={{ color: 'var(--tg-hint)' }}>
          {item.seller_rating_count > 0 && (
            <span className="inline-flex items-center gap-0.5 font-semibold" style={{ color: 'var(--tg-text)' }}>
              <Star size={11} fill="#D6FF4A" color="#D6FF4A" />
              {Number(item.seller_rating).toFixed(1)}
            </span>
          )}
          <span className="truncate min-w-0">
            {[place, item.seller_name].filter(Boolean).join(' · ') || t('mkt_local')}
          </span>
        </p>
        {showStatus && (
          <p className="text-[11px] font-semibold" style={{ color: 'var(--tg-hint)' }}>
            {t(`mkt_${item.status}`) || item.status}
          </p>
        )}
      </div>
    </button>
  )
}
