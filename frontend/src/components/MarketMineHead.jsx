import useApi from '../hooks/useApi'
import { MarketStars } from './MarketStars'
import { timeAgo } from '../lib/market'
import { useT } from '../i18n/LanguageContext'

const CITY_KEY = { khujand: 'mkt_city_khujand', spitamen: 'mkt_city_spitamen' }

function reviewWord(n, t) {
  const n10 = n % 10
  const n100 = n % 100
  if (n10 === 1 && n100 !== 11) return t('mkt_rev1')
  if (n10 >= 2 && n10 <= 4 && (n100 < 12 || n100 > 14)) return t('mkt_rev24')
  return t('mkt_rev5')
}

function Stat({ value, label }) {
  return (
    <div className="flex-1 min-w-0 text-center">
      <p className="text-base font-bold" style={{ color: 'var(--tg-text)', letterSpacing: '-0.03em' }}>{value}</p>
      <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>{label}</p>
    </div>
  )
}

export default function MarketMineHead({ userId }) {
  const { t, dateLocale } = useT()
  const { data: seller } = useApi(userId ? `market/seller/${userId}` : null)
  if (!seller) return null

  const sinceDate = seller.member_since ? new Date(seller.member_since) : null
  const since = sinceDate && !Number.isNaN(sinceDate.getTime())
    ? sinceDate.toLocaleDateString(dateLocale, { month: 'long', year: 'numeric' })
    : ''
  const cityKey = CITY_KEY[seller.city]
  const maxBar = Math.max(1, ...(seller.rating_counts || [0]))

  return (
    <div className="px-4 mb-4 flex flex-col gap-3">
      <div className="card p-4">
        <p className="text-[11px] font-semibold" style={{ color: 'var(--tg-hint)' }}>{t('mkt_as_buyers')}</p>
        <p className="text-lg font-bold mt-1" style={{ color: 'var(--tg-text)', letterSpacing: '-0.03em' }}>
          {seller.display_name}
        </p>
        {seller.username && (
          <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>@{seller.username}</p>
        )}
        <p className="text-sm mt-1" style={{ color: 'var(--tg-hint)' }}>
          {[cityKey ? t(cityKey) : '', since ? t('mkt_since', { date: since }) : ''].filter(Boolean).join(' · ')}
        </p>
        {seller.rating_count > 0 ? (
          <div className="flex items-center gap-2 mt-2">
            <MarketStars value={seller.rating_avg} size={16} />
            <span className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
              {Number(seller.rating_avg).toFixed(1)}
            </span>
            <span className="text-sm" style={{ color: 'var(--tg-hint)' }}>
              {seller.rating_count} {reviewWord(seller.rating_count, t)}
            </span>
          </div>
        ) : (
          <p className="text-sm mt-2" style={{ color: 'var(--tg-hint)' }}>{t('mkt_no_rating')}</p>
        )}
        <div className="flex w-full pt-3">
          <Stat value={seller.listings_count} label={t('mkt_on_sale')} />
          <Stat value={seller.sold_count || 0} label={t('mkt_sold_stat')} />
          <Stat value={seller.rating_count || 0} label={t('mkt_reviews')} />
        </div>
      </div>

      {seller.rating_count > 0 && (
        <div className="card p-4 flex flex-col gap-1.5">
          {[5, 4, 3, 2, 1].map((star) => {
            const n = seller.rating_counts?.[star - 1] || 0
            return (
              <div key={star} className="flex items-center gap-2">
                <span className="w-3 text-xs font-semibold" style={{ color: 'var(--tg-hint)' }}>{star}</span>
                <div className="flex-1 h-1.5 rounded-full overflow-hidden" style={{ background: 'var(--tg-secondary-bg)' }}>
                  <div className="h-full rounded-full" style={{ width: `${(n / maxBar) * 100}%`, background: '#D6FF4A' }} />
                </div>
                <span className="w-5 text-right text-[11px]" style={{ color: 'var(--tg-hint)' }}>{n}</span>
              </div>
            )
          })}
        </div>
      )}

      {(seller.reviews || []).length > 0 && (
        <div className="flex flex-col gap-2">
          <p className="section-title">{t('mkt_reviews')}</p>
          {seller.reviews.map((review) => (
            <div key={review.id} className="card p-4">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
                  {review.author_name || t('mkt_buyer')}
                </p>
                <span className="text-[11px] flex-shrink-0" style={{ color: 'var(--tg-hint)' }}>
                  {timeAgo(review.created_at, t)}
                </span>
              </div>
              <div className="mt-1"><MarketStars value={review.rating} /></div>
              {review.body && (
                <p className="text-sm mt-2 leading-relaxed whitespace-pre-wrap" style={{ color: 'var(--tg-text)' }}>
                  {review.body}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
