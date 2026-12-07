import { useEffect, useMemo, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  Plus, Search, ShoppingBag, ShieldCheck, SlidersHorizontal, Heart,
  Smartphone, Shirt, House, Baby, Sparkles, Car, LayoutGrid,
} from 'lucide-react'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import PageHeader from '../components/PageHeader'
import Modal, { ModalActions } from '../components/Modal'
import MarketCard from '../components/MarketCard'
import MarketMineHead from '../components/MarketMineHead'
import api from '../lib/api'
import { useT } from '../i18n/LanguageContext'
import { categoryKeys } from '../lib/market'
import { AIR_BEADS, AIR_TONES } from '../lib/airTones'
import LabStagger from '../motion/LabStagger'

const CAT_ICON = {
  electronics: Smartphone,
  clothes: Shirt,
  home: House,
  kids: Baby,
  beauty: Sparkles,
  auto: Car,
  other: LayoutGrid,
}

export default function Market() {
  const navigate = useNavigate()
  const location = useLocation()
  const { t } = useT()
  const { data: meta } = useApi('market/whoami')
  const isAdmin = !!meta?.is_admin
  const categories = categoryKeys(meta)

  const viewFromUrl = () => {
    const name = new URLSearchParams(location.search).get('view')
    if (name === 'mine' || name === 'fav' || name === 'shop') return name
    return location.state?.view === 'mine' ? 'mine' : 'shop'
  }
  const [view, setView] = useState(viewFromUrl)
  useEffect(() => {
    setView(viewFromUrl())
  }, [location.search, location.pathname, location.state])
  const showView = (id) => {
    setView(id)
    if (id === 'moderation') return
    navigate({ pathname: '/market', search: id === 'shop' ? '' : `?view=${id}` }, { replace: true })
  }
  const [q, setQ] = useState('')
  const [category, setCategory] = useState('')
  const [city, setCity] = useState('')
  const [sort, setSort] = useState('new')
  const [priceChip, setPriceChip] = useState('')
  const [draftSort, setDraftSort] = useState('new')
  const [draftPrice, setDraftPrice] = useState('')
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [favMap, setFavMap] = useState({})
  const [rejectId, setRejectId] = useState(null)
  const [rejectReason, setRejectReason] = useState('')
  const [rejecting, setRejecting] = useState(false)
  const [sellerHint, setSellerHint] = useState(() => {
    if (location.state?.sellerHint !== true) return false
    try { return localStorage.getItem('drop_mkt_seller_hint_closed') !== '1' } catch { return true }
  })

  const shopParams = useMemo(() => {
    const p = {}
    if (q.trim().length >= 2) p.q = q.trim()
    if (category) p.category = category
    if (city) p.city = city
    return p
  }, [q, category, city])

  const { data: shop, loading: loadingShop } = useApi(view === 'shop' ? 'market' : null, shopParams)
  const { data: mine, loading: loadingMine } = useApi(view === 'mine' ? 'market/mine' : null)
  const { data: favs, loading: loadingFav, reload: reloadFav } = useApi(view === 'fav' ? 'market/favorites' : null)
  const { data: queue, loading: loadingQueue, reload: reloadQueue } =
    useApi(view === 'moderation' && isAdmin ? 'market/moderation' : null)

  const paint = (item) => (
    item && Object.prototype.hasOwnProperty.call(favMap, item.id)
      ? { ...item, favorited: favMap[item.id] }
      : item
  )

  const shown = useMemo(() => {
    let list = (shop || []).map(paint)
    if (priceChip === '200') list = list.filter((i) => i.price != null && Number(i.price) <= 200)
    else if (priceChip === '500') list = list.filter((i) => i.price != null && Number(i.price) <= 500)
    else if (priceChip === '500p') list = list.filter((i) => i.price != null && Number(i.price) > 500)
    if (sort === 'cheap') list = [...list].sort((a, b) => (a.price ?? 1e15) - (b.price ?? 1e15))
    if (sort === 'exp') list = [...list].sort((a, b) => (b.price ?? -1) - (a.price ?? -1))
    return list
  }, [shop, sort, priceChip, favMap])

  const toggleFav = async (item) => {
    const current = item.id in favMap ? favMap[item.id] : !!item.favorited
    const next = !current
    setFavMap((m) => ({ ...m, [item.id]: next }))
    try {
      const res = await api.post(`market/${item.id}/favorite`)
      setFavMap((m) => ({ ...m, [item.id]: !!res.favorited }))
      if (view === 'fav') reloadFav()
    } catch {
      setFavMap((m) => ({ ...m, [item.id]: current }))
    }
  }

  const handleApprove = async (id) => {
    await api.post(`market/${id}/approve`)
    reloadQueue()
  }

  const handleReject = async () => {
    if (!rejectId) return
    setRejecting(true)
    try {
      await api.post(`market/${rejectId}/reject`, { reason: rejectReason.trim() })
      setRejectId(null)
      setRejectReason('')
      reloadQueue()
    } finally {
      setRejecting(false)
    }
  }

  const openFilters = () => {
    setDraftSort(sort)
    setDraftPrice(priceChip)
    setFiltersOpen(true)
  }

  const applyFilters = () => {
    setSort(draftSort)
    setPriceChip(draftPrice)
    setFiltersOpen(false)
  }

  const linkStyle = (on) => ({
    color: on ? 'var(--air-ink, #16131C)' : 'var(--tg-hint)',
    background: on ? 'var(--air-accent, var(--brand-blue))' : 'transparent',
  })

  return (
    <div className="min-h-screen pb-28 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader
        title={t('mkt_title')}
        subtitle={t('mkt_local')}
        action={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => showView(view === 'fav' ? 'shop' : 'fav')}
              className="icon-btn w-10 h-10 rounded-full flex items-center justify-center"
              aria-label={t('mkt_fav')}
            >
              <Heart size={18} fill={view === 'fav' ? 'var(--air-accent, #D6FF4A)' : 'none'} style={{ color: 'var(--tg-text)' }} />
            </button>
            <button
              type="button"
              onClick={() => navigate('/market/add')}
              className="icon-btn-primary w-10 h-10 rounded-full flex items-center justify-center"
            >
              <Plus size={20} />
            </button>
          </div>
        }
      />

      {sellerHint && (
        <div className="px-4 mb-3">
          <div className="card mkt-seller-hint">
            <p>{t('note_hint')}</p>
            <button
              type="button"
              aria-label={t('note_hint_close')}
              onClick={() => {
                try { localStorage.setItem('drop_mkt_seller_hint_closed', '1') } catch { /* ignore */ }
                setSellerHint(false)
              }}
            >
              ×
            </button>
          </div>
        </div>
      )}

      <div className="px-4 flex gap-2 mb-3">
        {[
          { id: 'shop', label: t('mkt_shop') },
          { id: 'mine', label: t('mkt_mine') },
          ...(isAdmin ? [{ id: 'moderation', label: t('mkt_mod') }] : []),
        ].map((tb) => (
          <button
            key={tb.id}
            type="button"
            onClick={() => showView(tb.id)}
            className="mkt-pick px-3 py-1.5 rounded-full text-xs font-semibold"
            style={linkStyle(view === tb.id)}
          >
            {tb.label}
            {tb.id === 'moderation' && queue?.length ? ` ${queue.length}` : ''}
          </button>
        ))}
      </div>

      {view === 'shop' && (
        <>
          <div className="sticky top-0 z-20 px-4 pb-3" style={{ background: 'var(--tg-bg)' }}>
            <div className="flex gap-2">
              <div
                className="flex-1 flex items-center gap-2 px-3 py-3"
                style={{ background: 'var(--tg-secondary-bg)', borderRadius: 28 }}
              >
                <Search size={18} style={{ color: 'var(--tg-hint)' }} />
                <input
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder={t('mkt_search')}
                  className="flex-1 bg-transparent text-sm outline-none"
                  style={{ color: 'var(--tg-text)' }}
                />
              </div>
              <button
                type="button"
                onClick={openFilters}
                className="w-12 h-12 rounded-full flex items-center justify-center flex-shrink-0"
                style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                aria-label={t('mkt_filters')}
              >
                <SlidersHorizontal size={18} />
              </button>
            </div>
            <div className="flex gap-2 mt-2">
              {[
                { id: '', label: t('mkt_all') },
                { id: 'khujand', label: t('mkt_city_khujand') },
                { id: 'spitamen', label: t('mkt_city_spitamen') },
              ].map((c) => (
                <button
                  key={c.id || 'all'}
                  type="button"
                  onClick={() => setCity(c.id)}
                  className="mkt-pick px-3 py-1.5 rounded-full text-xs font-semibold"
                  style={linkStyle(city === c.id)}
                >
                  {c.label}
                </button>
              ))}
            </div>
          </div>

          <div className="px-4 pt-1.5 pb-1 mb-4 overflow-x-auto no-scrollbar">
            <LabStagger className="flex gap-3 w-max" replay="cats" shift={0} step={42}>
            <CatBead
              label={t('mkt_all')}
              icon={LayoutGrid}
              color={AIR_TONES.home.accent}
              active={!category}
              onClick={() => setCategory('')}
            />
            {categories.map((key, i) => (
              <CatBead
                key={key}
                label={t(`mkt_cat_${key}`)}
                icon={CAT_ICON[key] || LayoutGrid}
                color={AIR_BEADS[i % AIR_BEADS.length]}
                active={category === key}
                onClick={() => setCategory(key === category ? '' : key)}
              />
            ))}
            </LabStagger>
          </div>

          {loadingShop ? <Loader /> : !shown.length ? (
            <EmptyState
              text={shop?.length ? t('mkt_filter_empty') : t('mkt_empty')}
              actionLabel={t('mkt_first')}
              onAction={() => navigate('/market/add')}
            />
          ) : (
            <LabStagger className="px-4 grid grid-cols-2 gap-3" replay={`${category}|${city}`} step={32}>
              {shown.map((item) => (
                <MarketCard
                  key={item.id}
                  item={item}
                  onFavorite={toggleFav}
                  onClick={() => navigate(`/market/${item.id}`)}
                />
              ))}
            </LabStagger>
          )}
        </>
      )}

      {view === 'fav' && (
        loadingFav ? <Loader /> : !(favs || []).length ? (
          <EmptyState text={t('mkt_fav_empty')} />
        ) : (
          <LabStagger className="px-4 grid grid-cols-2 gap-3" replay="fav" step={32}>
            {(favs || []).map(paint).filter((item) => item.favorited !== false).map((item) => (
              <MarketCard
                key={item.id}
                item={item}
                onFavorite={toggleFav}
                onClick={() => navigate(`/market/${item.id}`)}
              />
            ))}
          </LabStagger>
        )
      )}

      {view === 'mine' && (
        <>
          <MarketMineHead userId={meta?.user_id} />
          <p className="section-title px-4 mb-3">{t('mkt_listings')}</p>
          {loadingMine ? <Loader /> : !mine?.length ? (
            <EmptyState
              text={t('mkt_no_mine')}
              actionLabel={t('mkt_place')}
              onAction={() => navigate('/market/add')}
            />
          ) : (
            <LabStagger className="px-4 grid grid-cols-2 gap-3" replay="mine" step={32}>
              {mine.map(paint).map((item) => (
                <MarketCard
                  key={item.id}
                  item={item}
                  showStatus
                  onFavorite={item.status === 'approved' ? toggleFav : undefined}
                  onClick={() => navigate(`/market/${item.id}`)}
                />
              ))}
            </LabStagger>
          )}
        </>
      )}

      {view === 'moderation' && isAdmin && (
        loadingQueue ? <Loader /> : !queue?.length ? (
          <div className="text-center py-16">
            <ShieldCheck size={40} className="mx-auto mb-3" style={{ color: 'var(--tg-hint)' }} />
            <p style={{ color: 'var(--tg-hint)' }}>{t('mkt_queue_empty')}</p>
          </div>
        ) : (
          <div className="px-4 flex flex-col gap-3">
            {queue.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => navigate(`/market/${item.id}`)}
                className="card p-3 flex gap-3 text-left"
              >
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold line-clamp-1" style={{ color: 'var(--tg-text)' }}>{item.title}</p>
                  <p className="text-[11px] mt-1" style={{ color: 'var(--tg-hint)' }}>
                    {item.seller_name || t('mkt_seller')}
                  </p>
                  <div className="flex gap-2 mt-2">
                    <span
                      role="button"
                      onClick={(e) => { e.stopPropagation(); handleApprove(item.id) }}
                      className="mkt-pick px-3 py-1.5 rounded-full text-xs font-semibold"
                      style={{ background: 'var(--air-accent, #D6FF4A)', color: '#16131C' }}
                    >
                      {t('mkt_approve')}
                    </span>
                    <span
                      role="button"
                      onClick={(e) => { e.stopPropagation(); setRejectReason(''); setRejectId(item.id) }}
                      className="mkt-pick px-3 py-1.5 rounded-full text-xs font-semibold"
                      style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                    >
                      {t('mkt_reject')}
                    </span>
                  </div>
                </div>
              </button>
            ))}
          </div>
        )
      )}

      <Modal
        open={filtersOpen}
        onClose={() => setFiltersOpen(false)}
        title={t('mkt_filters')}
        footer={
          <ModalActions
            onCancel={() => setFiltersOpen(false)}
            onConfirm={applyFilters}
            confirmLabel={t('save')}
          />
        }
      >
        <p className="text-xs mb-2" style={{ color: 'var(--tg-hint)' }}>{t('mkt_price')}</p>
        <div className="flex flex-wrap gap-2 mb-4">
          {[
            { id: '', label: t('mkt_price_all') },
            { id: '200', label: t('mkt_price_200') },
            { id: '500', label: t('mkt_price_500') },
            { id: '500p', label: t('mkt_price_500p') },
          ].map((c) => (
            <button
              key={c.id || 'all'}
              type="button"
              onClick={() => setDraftPrice(c.id)}
              className="mkt-pick px-3 py-1.5 rounded-full text-xs font-semibold"
              style={linkStyle(draftPrice === c.id)}
            >
              {c.label}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2 pb-2">
          {[
            { id: 'new', label: t('mkt_sort_new') },
            { id: 'cheap', label: t('mkt_sort_cheap') },
            { id: 'exp', label: t('mkt_sort_exp') },
          ].map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setDraftSort(c.id)}
              className="mkt-pick px-3 py-1.5 rounded-full text-xs font-semibold"
              style={linkStyle(draftSort === c.id)}
            >
              {c.label}
            </button>
          ))}
        </div>
      </Modal>

      <Modal
        open={!!rejectId}
        onClose={() => { if (!rejecting) setRejectId(null) }}
        title={t('mkt_reject')}
        footer={
          <ModalActions
            onCancel={() => setRejectId(null)}
            onConfirm={handleReject}
            confirmLabel={t('mkt_reject')}
            loading={rejecting}
            danger
          />
        }
      >
        <p className="text-sm mb-3" style={{ color: 'var(--tg-hint)' }}>{t('mkt_reject_reason')}</p>
        <input
          type="text"
          value={rejectReason}
          onChange={(e) => setRejectReason(e.target.value)}
          className="w-full rounded-xl px-4 py-3.5 text-sm outline-none"
          style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
        />
      </Modal>
    </div>
  )
}

function CatBead({ label, icon: Icon, color, active, onClick }) {
  return (
    <button type="button" data-lab="" onClick={onClick} className="mkt-pick flex flex-col items-center gap-1.5 flex-shrink-0 w-16">
      <span
        className="flex items-center justify-center"
        style={{
          width: 48,
          height: 48,
          borderRadius: 999,
          background: color,
          boxShadow: active ? '0 0 0 2px var(--tg-bg), 0 0 0 4px var(--tg-text)' : 'none',
        }}
      >
        <Icon size={20} strokeWidth={2.2} color={AIR_TONES.home.ink} />
      </span>
      <span className="text-[10px] leading-tight text-center line-clamp-2" style={{ color: 'var(--tg-hint)' }}>
        {label}
      </span>
    </button>
  )
}

function EmptyState({ text, actionLabel, onAction }) {
  return (
    <div className="text-center py-16 px-6">
      <ShoppingBag size={40} className="mx-auto mb-3" style={{ color: 'var(--tg-hint)' }} />
      <p style={{ color: 'var(--tg-hint)' }}>{text}</p>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mt-4 px-5 py-2.5 rounded-full text-sm font-semibold"
          style={{ background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }}
        >
          {actionLabel}
        </button>
      )}
    </div>
  )
}
