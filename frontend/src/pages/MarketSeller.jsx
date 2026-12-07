import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft, ShoppingBag, Store } from 'lucide-react'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import MarketCard from '../components/MarketCard'
import { MarketStars, StarPicker } from '../components/MarketStars'
import api from '../lib/api'
import { timeAgo } from '../lib/market'
import { useT } from '../i18n/LanguageContext'
import { useToast } from '../components/ToastProvider'
import { SAFE_BOTTOM } from '../lib/telegramSafeArea'

const CITY_KEY = { khujand: 'mkt_city_khujand', spitamen: 'mkt_city_spitamen' }

function initials(name) {
  return (name || '')
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? '')
    .join('')
}

function formatMemberSince(iso, locale) {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return null
  return d.toLocaleDateString(locale, { month: 'long', year: 'numeric' })
}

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

export default function MarketSeller() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { toast } = useToast()
  const { data: seller, loading, error, reload } = useApi(`market/seller/${id}`)
  const [rating, setRating] = useState(0)
  const [body, setBody] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const mine = seller?.reviews?.find((r) => r.is_mine)
    setRating(mine?.rating || 0)
    setBody(mine?.body || '')
  }, [seller])

  if (loading) return <Loader full />

  if (error || !seller) {
    return (
      <div
        className="min-h-screen flex flex-col items-center justify-center px-6 text-center"
        style={{ background: 'var(--tg-bg)' }}
      >
        <Store size={40} className="mb-3" style={{ color: 'var(--tg-hint)' }} />
        <p style={{ color: 'var(--tg-hint)' }}>{error || t('mkt_seller_nf')}</p>
        <button
          onClick={() => navigate('/market')}
          className="mt-4 px-5 py-2.5 rounded-full text-sm font-semibold"
          style={{ background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }}
        >
          {t('mkt_to_market')}
        </button>
      </div>
    )
  }

  const letters = initials(seller.display_name)
  const since = formatMemberSince(seller.member_since, dateLocale)
  const cityKey = CITY_KEY[seller.city]
  const mine = seller.reviews?.find((r) => r.is_mine)
  const maxBar = Math.max(1, ...(seller.rating_counts || [0]))

  async function saveReview() {
    if (!rating) {
      toast(t('mkt_rate_need'), { type: 'error' })
      return
    }
    setBusy(true)
    try {
      await api.post(`market/seller/${id}/review`, { rating, body })
      toast(t('mkt_review_saved'))
      reload()
    } catch (e) {
      toast(e.message || t('mkt_send_fail'), { type: 'error' })
    } finally {
      setBusy(false)
    }
  }

  async function removeReview() {
    setBusy(true)
    try {
      await api.delete(`market/seller/${id}/review`)
      setRating(0)
      setBody('')
      reload()
    } catch (e) {
      toast(e.message || t('mkt_send_fail'), { type: 'error' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="min-h-screen animate-fade-in"
      style={{ background: 'var(--tg-bg)', paddingBottom: `calc(24px + ${SAFE_BOTTOM})` }}
    >
      <div className="flex items-center gap-3 px-4 pt-4 pb-3">
        <button
          onClick={() => navigate(-1)}
          className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
        >
          <ArrowLeft size={18} style={{ color: 'var(--tg-text)' }} />
        </button>
        <h1 className="text-base font-bold truncate" style={{ color: 'var(--tg-text)', letterSpacing: '-0.03em' }}>
          {t('mkt_seller_profile')}
        </h1>
      </div>

      <div className="mx-4 card p-5 flex flex-col items-center text-center gap-3">
        <div
          className="w-20 h-20 rounded-full flex items-center justify-center flex-shrink-0"
          style={{ background: 'var(--air-accent, #D6FF4A)', color: 'var(--air-ink, #16131C)' }}
        >
          {letters
            ? <span className="text-2xl font-bold select-none">{letters}</span>
            : <Store size={32} />}
        </div>
        <div>
          <p className="text-lg font-bold leading-tight" style={{ color: 'var(--tg-text)', letterSpacing: '-0.03em' }}>
            {seller.display_name}
          </p>
          {seller.username && (
            <p className="text-sm mt-0.5" style={{ color: 'var(--tg-hint)' }}>@{seller.username}</p>
          )}
        </div>
        <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>
          {[cityKey ? t(cityKey) : '', since ? t('mkt_since', { date: since }) : ''].filter(Boolean).join(' · ')}
        </p>
        {seller.rating_count > 0 ? (
          <div className="flex items-center gap-2">
            <MarketStars value={seller.rating_avg} size={16} />
            <span className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
              {Number(seller.rating_avg).toFixed(1)}
            </span>
            <span className="text-sm" style={{ color: 'var(--tg-hint)' }}>
              {seller.rating_count} {reviewWord(seller.rating_count, t)}
            </span>
          </div>
        ) : (
          <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('mkt_no_rating')}</p>
        )}
        <div className="flex w-full pt-1">
          <Stat value={seller.listings_count} label={t('mkt_on_sale')} />
          <Stat value={seller.sold_count || 0} label={t('mkt_sold_stat')} />
          <Stat value={seller.rating_count || 0} label={t('mkt_reviews')} />
        </div>
      </div>

      {seller.rating_count > 0 && (
        <div className="mx-4 mt-3 card p-4 flex flex-col gap-1.5">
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

      {!seller.is_self && (
        <div className="mx-4 mt-3 card p-4">
          <p className="text-sm font-semibold mb-2" style={{ color: 'var(--tg-text)' }}>
            {mine ? t('mkt_review_edit') : t('mkt_review_write')}
          </p>
          <StarPicker value={rating} onChange={setRating} />
          <textarea
            value={body}
            onChange={(e) => setBody(e.target.value.slice(0, 500))}
            placeholder={t('mkt_review_ph')}
            className="w-full mt-3 rounded-2xl px-3 py-2.5 text-sm outline-none"
            style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)', minHeight: 84 }}
          />
          <div className="flex gap-2 mt-3">
            <button
              type="button"
              disabled={busy}
              onClick={saveReview}
              className="flex-1 py-3 rounded-2xl text-sm font-semibold disabled:opacity-50"
              style={{ background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }}
            >
              {t('mkt_review_send')}
            </button>
            {mine && (
              <button
                type="button"
                disabled={busy}
                onClick={removeReview}
                className="px-4 py-3 rounded-2xl text-sm font-semibold disabled:opacity-50"
                style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
              >
                {t('mkt_review_del')}
              </button>
            )}
          </div>
        </div>
      )}

      <div className="px-4 mt-5">
        <p className="section-title mb-3">{t('mkt_reviews')}</p>
        {(seller.reviews || []).length === 0 ? (
          <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('mkt_no_rating')}</p>
        ) : (
          <div className="flex flex-col gap-2">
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

      <div className="px-4 mt-5">
        <p className="section-title mb-3">
          {t('mkt_listings')}{seller.listings_count > 0 ? ` · ${seller.listings_count}` : ''}
        </p>
        {seller.listings.length === 0 ? (
          <div className="text-center py-12">
            <ShoppingBag size={36} className="mx-auto mb-2" style={{ color: 'var(--tg-hint)' }} />
            <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('mkt_no_listings')}</p>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            {seller.listings.map((item) => (
              <MarketCard key={item.id} item={item} onClick={() => navigate(`/market/${item.id}`)} />
            ))}
          </div>
        )}
      </div>

      {(seller.sold_listings || []).length > 0 && (
        <div className="px-4 mt-5">
          <p className="section-title mb-3">{t('mkt_sold_block')}</p>
          <div className="grid grid-cols-2 gap-3">
            {seller.sold_listings.map((item) => (
              <MarketCard key={item.id} item={item} onClick={() => navigate(`/market/${item.id}`)} />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
