import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { ArrowLeft, Trash2, MessageCircle, ShoppingBag, CheckCircle2, XCircle, Store, Pencil, Share2, Send, Heart, ChevronRight, Star } from 'lucide-react'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useToast } from '../components/ToastProvider'
import api, { mediaUrl } from '../lib/api'
import { useTelegram } from '../lib/tg'
import { formatPrice, timeAgo, telegramHref, phoneHref, openTgLink, shareListing, listingPlace } from '../lib/market'
import MarketCard from '../components/MarketCard'
import { useT } from '../i18n/LanguageContext'
import { SAFE_BOTTOM } from '../lib/telegramSafeArea'

export default function MarketDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { showConfirm } = useTelegram()
  const { toast } = useToast()
  const { data: item, loading, error, reload } = useApi(`market/${id}`)
  const { data: similar } = useApi(id ? `market/${id}/similar` : null)
  const [idx, setIdx] = useState(0)
  const [touchX, setTouchX] = useState(null)
  const [fav, setFav] = useState(null)
  const [busy, setBusy] = useState(false)
  const [contactOpen, setContactOpen] = useState(false)
  const [contactMsg, setContactMsg] = useState('')

  if (loading) return <Loader full />
  if (error || !item) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center px-6 text-center" style={{ background: 'var(--tg-bg)' }}>
        <ShoppingBag size={40} className="mb-3" style={{ color: 'var(--tg-hint)' }} />
        <p style={{ color: 'var(--tg-hint)' }}>{error || t('mkt_not_found')}</p>
        <button onClick={() => navigate('/market')} className="mt-4 px-5 py-2.5 rounded-full text-sm font-semibold text-white"
          style={{ background: 'var(--brand-blue)' }}>{t('mkt_to_market')}</button>
      </div>
    )
  }

  const photos = item.photos || []
  const sold = item.status === 'sold'
  const canContact = !item.is_owner && item.status === 'approved'
  const tgHref = telegramHref(item.contact, item.seller_username)
  const tel = phoneHref(item.contact)

  const sendContact = async () => {
    setBusy(true)
    try {
      await api.post(`market/${id}/contact`, { message: contactMsg.trim() })
      setContactOpen(false)
      setContactMsg('')
      toast(t('mkt_sent'))
    } catch (e) {
      toast(e.message || t('mkt_send_fail'), { type: 'error' })
    } finally {
      setBusy(false)
    }
  }

  const doDelete = () => {
    const run = async () => {
      setBusy(true)
      try { await api.delete(`market/${id}`); navigate('/market') } finally { setBusy(false) }
    }
    if (showConfirm) showConfirm(t('mkt_del_q'), (ok) => { if (ok) run() })
    else if (window.confirm(t('mkt_del_q'))) run()
  }

  const doSold = () => {
    const run = async () => {
      setBusy(true)
      try {
        await api.post(`market/${id}/sold`)
        await reload()
      } finally { setBusy(false) }
    }
    if (showConfirm) showConfirm(t('mkt_sold_q'), (ok) => { if (ok) run() })
    else if (window.confirm(t('mkt_sold_q'))) run()
  }

  const moderate = async (action) => {
    setBusy(true)
    try {
      if (action === 'reject') {
        const reason = window.prompt(t('mkt_reject_reason')) ?? ''
        await api.post(`market/${id}/reject`, { reason })
      } else {
        await api.post(`market/${id}/approve`)
      }
      navigate('/market')
    } finally { setBusy(false) }
  }

  const catLabel = item.category ? t(`mkt_cat_${item.category}`) : item.category_label
  const liked = fav == null ? !!item.favorited : fav
  const place = listingPlace(item, t)
  const condLabel = item.condition ? t(`mkt_cond_${item.condition}`) : ''

  const swipe = (clientX) => {
    if (touchX == null || photos.length < 2) return
    const dx = clientX - touchX
    if (dx > 40) setIdx((i) => (i - 1 + photos.length) % photos.length)
    else if (dx < -40) setIdx((i) => (i + 1) % photos.length)
    setTouchX(null)
  }

  const toggleFav = async () => {
    const next = !liked
    setFav(next)
    try {
      const res = await api.post(`market/${id}/favorite`)
      setFav(!!res.favorited)
    } catch {
      setFav(!next)
    }
  }

  return (
    <div className="min-h-screen animate-fade-in"
      style={{ background: 'var(--tg-bg)', paddingBottom: `calc(120px + ${SAFE_BOTTOM})` }}>
      <div className="flex items-center gap-3 px-4 pt-4 pb-3">
        <button onClick={() => navigate(-1)}
          className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center">
          <ArrowLeft size={18} style={{ color: 'var(--tg-text)' }} />
        </button>
        <h1 className="text-base font-bold truncate flex-1" style={{ color: 'var(--tg-text)', letterSpacing: '-0.03em' }}>{t('mkt_listing')}</h1>
        <button
          type="button"
          onClick={() => shareListing({ id: item.id, title: item.title, price: item.price, currency: item.currency, t, locale: dateLocale })}
          className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center"
        >
          <Share2 size={16} style={{ color: 'var(--tg-text)' }} />
        </button>
        {item.status === 'approved' && !item.is_owner && (
          <button type="button" onClick={toggleFav} className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center">
            <Heart size={16} fill={liked ? '#D6FF4A' : 'none'} color="#D6FF4A" />
          </button>
        )}
      </div>

      <div
        className="relative w-full aspect-square flex items-center justify-center overflow-hidden"
        style={{ background: 'var(--tg-secondary-bg)' }}
        onTouchStart={(e) => setTouchX(e.changedTouches[0].clientX)}
        onTouchEnd={(e) => swipe(e.changedTouches[0].clientX)}
      >
        {photos.length ? (
          <img src={mediaUrl(photos[idx])} alt={item.title} className="w-full h-full object-contain" />
        ) : (
          <ShoppingBag size={56} style={{ color: 'var(--tg-hint)' }} />
        )}
        {sold && (
          <div className="absolute inset-0 flex items-center justify-center" style={{ background: 'rgba(0,0,0,0.4)' }}>
            <span className="px-4 py-2 rounded-full text-white font-bold" style={{ background: '#374151' }}>{t('mkt_sold')}</span>
          </div>
        )}
        {photos.length > 1 && (
          <>
            <div className="absolute bottom-2 left-1/2 -translate-x-1/2 flex gap-1.5">
              {photos.map((_, i) => (
                <span key={i} className="w-1.5 h-1.5 rounded-full"
                  style={{ background: i === idx ? '#fff' : 'rgba(255,255,255,0.5)' }} />
              ))}
            </div>
          </>
        )}
      </div>

      <div className="px-4 pt-4 flex flex-col gap-3">
        <div>
          <p className="text-3xl font-bold" style={{ color: 'var(--air-accent, var(--brand-blue))', letterSpacing: '-0.04em' }}>
            {formatPrice(item.price, item.currency, t, dateLocale)}
          </p>
          <h2 className="text-lg font-semibold mt-1" style={{ color: 'var(--tg-text)' }}>{item.title}</h2>
          <p className="text-xs mt-1" style={{ color: 'var(--tg-hint)' }}>
            {[place, condLabel, t('mkt_local'), timeAgo(item.created_at, t)].filter(Boolean).join(' · ')}
          </p>
          {item.category && catLabel && catLabel !== `mkt_cat_${item.category}` && (
            <span className="inline-block mt-2 px-2.5 py-1 rounded-full text-xs font-medium"
              style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}>
              {catLabel}
            </span>
          )}
        </div>

        {item.status !== 'approved' && item.status !== 'sold' && (
          <div className="rounded-xl px-4 py-3 text-sm"
            style={item.status === 'rejected'
              ? { background: '#ef44441a', color: '#ef4444' }
              : { background: '#f59e0b1a', color: '#b45309' }}>
            {item.status === 'rejected'
              ? t('mkt_rejected_mod', { reason: item.reject_reason ? t('mkt_reason_p', { r: item.reject_reason }) : '' })
              : t('mkt_on_mod')}
          </div>
        )}

        {item.description && (
          <div className="card p-4">
            <p className="text-sm leading-relaxed whitespace-pre-wrap" style={{ color: 'var(--tg-text)' }}>
              {item.description}
            </p>
          </div>
        )}

        <button
          onClick={() => !item.is_owner && navigate(`/market/seller/${item.user_id ?? ''}`)}
          disabled={item.is_owner || !item.user_id}
          className="card p-4 w-full flex items-center gap-3 active:opacity-70 transition-opacity"
          style={{ textAlign: 'left' }}
        >
          <div
            className="w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0"
            style={{ background: 'var(--tg-secondary-bg)' }}
          >
            <Store size={18} style={{ color: 'var(--brand-blue)' }} />
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>
              {item.is_owner ? t('mkt_your') : t('mkt_seller')}
            </p>
            <p className="text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
              {item.seller_name || t('mkt_user')}
            </p>
            {item.seller_rating_count > 0 && !item.is_owner && (
              <p className="text-xs mt-0.5 inline-flex items-center gap-1" style={{ color: 'var(--tg-text)' }}>
                <Star size={12} fill="#D6FF4A" color="#D6FF4A" />
                {Number(item.seller_rating).toFixed(1)}
                <span style={{ color: 'var(--tg-hint)' }}>· {item.seller_rating_count}</span>
              </p>
            )}
            {item.seller_count > 0 && !item.is_owner && (
              <p className="text-xs mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                {t('mkt_seller_count', { n: item.seller_count })}
              </p>
            )}
            {item.contact && (
              <p className="text-xs truncate mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                {item.contact}
              </p>
            )}
          </div>
          {!item.is_owner && item.user_id && (
            <ChevronRight size={16} style={{ color: 'var(--tg-hint)', flexShrink: 0 }} />
          )}
        </button>

        {(similar || []).length > 0 && (
          <div className="mt-2">
            <p className="section-title mb-2">{t('mkt_similar')}</p>
            <div className="grid grid-cols-2 gap-3">
              {similar.map((s) => (
                <MarketCard key={s.id} item={s} onClick={() => { setIdx(0); navigate(`/market/${s.id}`) }} />
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="fixed bottom-0 left-0 right-0 px-4 py-3 border-t flex flex-col gap-2 z-50"
        style={{
          background: 'var(--tg-bg)',
          borderColor: 'var(--border)',
          paddingBottom: `calc(12px + ${SAFE_BOTTOM})`,
          boxShadow: '0 -4px 16px rgba(0,0,0,0.08)',
        }}>
        {item.is_owner ? (
          <>
            <div className="flex gap-2">
              <button type="button" onClick={() => navigate(`/market/${id}/edit`)} disabled={busy}
                className="flex-1 py-3.5 rounded-2xl font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50"
                style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}>
                <Pencil size={16} /> {t('mkt_edit')}
              </button>
              {item.status === 'approved' && (
                <button type="button" onClick={doSold} disabled={busy}
                  className="flex-1 py-3.5 rounded-2xl font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50"
                  style={{ background: '#10b9811a', color: '#059669' }}>
                  {t('mkt_mark_sold')}
                </button>
              )}
            </div>
            <button onClick={doDelete} disabled={busy}
              className="w-full py-3 rounded-2xl font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50"
              style={{ background: '#ef44441a', color: '#ef4444' }}>
              <Trash2 size={16} /> {t('mkt_delete')}
            </button>
          </>
        ) : canContact ? (
          <>
            <button
              onClick={() => {
                if (tgHref) openTgLink(tgHref)
                else if (tel) window.location.href = tel
                else setContactOpen(true)
              }}
              disabled={busy}
              className="w-full py-3.5 rounded-2xl text-white font-semibold text-sm flex items-center justify-center gap-2 disabled:opacity-50"
              style={{ background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }}
            >
              {tgHref ? <Send size={18} /> : <MessageCircle size={18} />}
              {t('mkt_write')}
            </button>
            {tgHref && (
              <button type="button" onClick={() => setContactOpen(true)}
                className="text-center text-xs py-1" style={{ color: 'var(--brand-blue)' }}>
                {t('mkt_via_bot')}
              </button>
            )}
          </>
        ) : (
          <div className="flex-1 py-3.5 text-center text-sm" style={{ color: 'var(--tg-hint)' }}>
            {sold ? t('mkt_sold') : item.status === 'approved' ? t('mkt_no_contact') : t('mkt_on_mod_short')}
          </div>
        )}

        {item.status === 'pending' && !item.is_owner && (
          <div className="flex gap-2">
            <button onClick={() => moderate('approve')} disabled={busy}
              className="flex-1 py-3 rounded-2xl text-white font-semibold text-sm flex items-center justify-center gap-1 disabled:opacity-50"
              style={{ background: '#10b981' }}>
              <CheckCircle2 size={18} /> {t('mkt_approve')}
            </button>
            <button onClick={() => moderate('reject')} disabled={busy}
              className="flex-1 py-3 rounded-2xl text-white font-semibold text-sm flex items-center justify-center gap-1 disabled:opacity-50"
              style={{ background: '#ef4444' }}>
              <XCircle size={18} /> {t('mkt_reject')}
            </button>
          </div>
        )}
      </div>

      <Modal
        open={contactOpen}
        onClose={() => !busy && setContactOpen(false)}
        title={t('mkt_write_seller')}
        noTabBar
        footer={
          <ModalActions
            onCancel={() => setContactOpen(false)}
            onConfirm={sendContact}
            confirmLabel={t('send')}
            loading={busy}
          />
        }
      >
        <div className="card overflow-hidden mb-4 flex gap-3 p-3">
          <div className="w-16 h-16 rounded-xl overflow-hidden flex-shrink-0 flex items-center justify-center"
            style={{ background: 'var(--tg-secondary-bg)' }}>
            {photos[0]
              ? <img src={mediaUrl(photos[0])} alt="" className="w-full h-full object-cover" />
              : <ShoppingBag size={24} style={{ color: 'var(--tg-hint)' }} />}
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold line-clamp-2" style={{ color: 'var(--tg-text)' }}>{item.title}</p>
            <p className="text-sm font-bold mt-1" style={{ color: 'var(--brand-blue)' }}>
              {formatPrice(item.price, item.currency, t, dateLocale)}
            </p>
            {catLabel && catLabel !== `mkt_cat_${item.category}` && (
              <p className="text-xs mt-0.5" style={{ color: 'var(--tg-hint)' }}>{catLabel}</p>
            )}
          </div>
        </div>

        <p className="text-xs mb-2" style={{ color: 'var(--tg-hint)' }}>
          {t('mkt_contact_hint')}
        </p>
        <textarea
          rows={4}
          value={contactMsg}
          onChange={(e) => setContactMsg(e.target.value)}
          placeholder={t('mkt_msg_ph')}
          className="w-full rounded-xl px-4 py-3 text-sm outline-none resize-none"
          style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
          maxLength={500}
        />
        <p className="text-[10px] text-right mt-1" style={{ color: 'var(--tg-hint)' }}>
          {contactMsg.length}/500
        </p>
      </Modal>
    </div>
  )
}
