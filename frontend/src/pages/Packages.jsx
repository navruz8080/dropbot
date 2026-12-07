import { useState, useMemo } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Plus, Search, Package, Clock, ChevronRight, SlidersHorizontal, RotateCw } from 'lucide-react'
import useApi from '../hooks/useApi'
import StatusBadge from '../components/StatusBadge'
import ErrorState from '../components/ErrorState'
import PageHeader from '../components/PageHeader'
import { SkeletonList } from '../components/Skeleton'
import { hapticSelect, hapticTap } from '../lib/haptics'
import { useT } from '../i18n/LanguageContext'
import { groupPackagesByBox } from '../lib/groupPackagesByBox'
import LabStagger from '../motion/LabStagger'

const FILTERS = [
  { key: 'all', tKey: 'pkg_all', statuses: null },
  { key: 'china', tKey: 'pkg_filter_china', statuses: ['AWAITING_IU', 'IU_STOCK', 'PENDING', 'IN_STOCK'] },
  { key: 'in_transit', tKey: 'pkg_filter_transit', statuses: ['IN_TRANSIT'] },
  { key: 'at_pvz', tKey: 'pkg_filter_pvz', statuses: ['AT_PVZ'] },
  { key: 'ready_for_pickup', tKey: 'pkg_filter_pickup', statuses: ['READY_FOR_PICKUP'] },
  { key: 'problem', tKey: 'pkg_filter_problem', statuses: ['PROBLEM'] },
]

export default function Packages() {
  const navigate = useNavigate()
  const location = useLocation()
  const { t, dateLocale } = useT()
  const [tab, setTab] = useState('active')
  const [search, setSearch] = useState('')
  /* Заход с баннера «можно забрать» на главной сразу открывает нужный фильтр. */
  const [statusFilter, setStatusFilter] = useState(location.state?.filter || 'all')

  const activeReq = useApi('packages/active')
  const historyReq = useApi('packages/history')
  const req = tab === 'active' ? activeReq : historyReq
  const { data: active } = activeReq
  const { data: history } = historyReq

  const tabItems = tab === 'active' ? (active || []) : (history || [])

  const items = useMemo(() => {
    const raw = tab === 'active' ? (active || []) : (history || [])
    if (tab !== 'active' || statusFilter === 'all') return raw
    const match = FILTERS.find((f) => f.key === statusFilter)
    if (!match?.statuses) return raw
    return raw.filter((p) => match.statuses.includes(p.status))
  }, [tab, active, history, statusFilter])

  const filtered = useMemo(() => {
    if (search.length < 2) return items
    const q = search.toLowerCase()
    return items.filter(p =>
      p.track_number?.toLowerCase().includes(q) ||
      (p.custom_label || p.description || '')?.toLowerCase().includes(q))
  }, [items, search])

  const boxGroups = useMemo(() => groupPackagesByBox(filtered), [filtered])
  const showBoxGroups = boxGroups.some((g) => g.key !== '__none__')

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('pkg_title')}
        action={
          <div className="flex items-center gap-2">
            <button onClick={() => { hapticTap(); req.reload() }} aria-label={t('refresh')}
              className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center active:opacity-70">
              <RotateCw size={17} className={req.refreshing ? 'animate-spin' : ''}
                style={{ color: 'var(--tg-hint)' }} />
            </button>
            <button onClick={() => navigate('/packages/add')} aria-label={t('pkg_add')}
              className="icon-btn-primary w-9 h-9 rounded-xl flex items-center justify-center active:opacity-85">
              <Plus size={20} color="#fff" />
            </button>
          </div>
        }
      />

      <div className="flex px-4 gap-2 mb-3">
        {[
          { key: 'active',  label: t('pkg_active'), Icon: Package },
          { key: 'history', label: t('pkg_history'), Icon: Clock   },
        ].map(({ key, label, Icon }) => (
          <button key={key} onClick={() => { hapticSelect(); setTab(key) }}
            className="flex items-center gap-1.5 px-4 py-2 rounded-full text-sm font-medium transition-all"
            style={tab === key
              ? { background: 'var(--brand-blue)', color: '#fff' }
              : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}>
            <Icon size={14} />
            {label}
            {tab === key && tabItems.length > 0 && (
              <span className="ml-1 bg-white/25 text-white text-[10px] rounded-full min-w-4 h-4 px-1 flex items-center justify-center font-bold">
                {tabItems.length}
              </span>
            )}
          </button>
        ))}
      </div>

      <div className="px-4 mb-2">
        <div className="flex items-center gap-2 rounded-xl px-3 py-2.5"
             style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}>
          <Search size={15} style={{ color: 'var(--tg-hint)', flexShrink: 0 }} />
          <input type="text" placeholder={t('pkg_search')}
            value={search} onChange={e => setSearch(e.target.value)}
            className="flex-1 text-sm outline-none border-none bg-transparent"
            style={{ color: 'var(--tg-text)' }} />
          {search && (
            <button type="button" onClick={() => setSearch('')} className="text-xs" style={{ color: 'var(--tg-hint)' }}>✕</button>
          )}
        </div>
      </div>

      {tab === 'active' && (
        <div className="px-4 mb-3">
          <div className="flex items-center gap-1.5 mb-2">
            <SlidersHorizontal size={12} style={{ color: 'var(--tg-hint)' }} />
            <span className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: 'var(--tg-hint)' }}>
              {t('pkg_status')}
            </span>
          </div>
          <div className="flex gap-2 overflow-x-auto pb-1 -mx-1 px-1" style={{ WebkitOverflowScrolling: 'touch' }}>
            {FILTERS.map(({ key, tKey }) => (
              <button
                key={key}
                type="button"
                onClick={() => { hapticSelect(); setStatusFilter(key) }}
                className="flex-shrink-0 px-3 py-1.5 rounded-full text-xs font-medium whitespace-nowrap transition-all"
                style={statusFilter === key
                  ? { background: 'var(--brand-blue)', color: '#fff' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)', border: '1px solid var(--border)' }}
              >
                {t(tKey)}
              </button>
            ))}
          </div>
        </div>
      )}

      {req.error ? <ErrorState onRetry={req.retry} /> : req.loading ? <SkeletonList /> : (
        <LabStagger className="px-4 flex flex-col gap-2" replay={`${tab}:${statusFilter}`} step={40}>
          {filtered.length === 0 ? (
            <div data-lab="" className="text-center py-16">
              <Package size={40} className="mx-auto mb-3" style={{ color: 'var(--tg-hint)' }} />
              <p className="font-medium" style={{ color: 'var(--tg-hint)' }}>
                {search ? t('pkg_empty_search') : tab === 'active' ? t('pkg_empty_active') : t('pkg_empty_history')}
              </p>
              {tab === 'active' && !search && (
                <button onClick={() => navigate('/packages/add')}
                  className="mt-4 px-5 py-2.5 rounded-full text-sm font-semibold text-white"
                  style={{ background: 'var(--brand-blue)' }}>
                  {t('pkg_add')}
                </button>
              )}
            </div>
          ) : showBoxGroups ? (
            boxGroups.map((g) => (
              <div key={g.key} className="flex flex-col gap-2">
                <div className="flex items-center gap-2 px-0.5 pt-1">
                  <Package size={14} style={{ color: g.boxCode ? 'var(--brand-blue)' : 'var(--tg-hint)' }} />
                  <p className="text-xs font-semibold flex-1 min-w-0 truncate" style={{ color: 'var(--tg-text)' }}>
                    {g.boxCode ? t('pkg_box_name', { code: g.boxCode }) : t('pkg_no_box')}
                  </p>
                  <span className="text-[11px] flex-shrink-0" style={{ color: 'var(--tg-hint)' }}>
                    {t('pkg_box_cnt', { n: g.packages.length })}
                  </span>
                </div>
                {g.packages.map((pkg) => (
                  <PackageCard
                    key={pkg.id}
                    pkg={pkg}
                    dateLocale={dateLocale}
                    t={t}
                    onClick={() => navigate(`/packages/${pkg.id}`)}
                  />
                ))}
              </div>
            ))
          ) : filtered.map(pkg => (
            <PackageCard
              key={pkg.id}
              pkg={pkg}
              dateLocale={dateLocale}
              t={t}
              onClick={() => navigate(`/packages/${pkg.id}`)}
            />
          ))}
        </LabStagger>
      )}
    </div>
  )
}

function PackageCard({ pkg, dateLocale, onClick, t }) {
  const ready = pkg.status === 'READY_FOR_PICKUP'
  return (
    <button
      type="button"
      data-lab=""
      onClick={onClick}
      className="card p-4 text-left w-full active:opacity-75 transition-opacity flex items-center gap-3"
    >
      <div className="pkg-mark w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
           data-status={pkg.status || ''}
           style={{ background: ready ? '#10b98120' : (pkg.status_color ? pkg.status_color + '20' : 'var(--tg-secondary-bg)') }}>
        <Package size={18} color={ready ? '#059669' : (pkg.status_color || 'var(--tg-hint)')} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="font-semibold text-sm truncate" style={{ color: 'var(--tg-text)' }}>
          {pkg.custom_label || pkg.description || pkg.track_number}
        </p>
        {ready ? (
          <p className="pkg-ready text-sm font-bold mt-0.5 truncate" style={{ color: '#059669' }}>
            {t('pkg_can_pickup')}{pkg.pvz_name ? ` · ${pkg.pvz_name}` : ''}
          </p>
        ) : (
          <p className="text-xs mt-0.5 truncate font-mono" style={{ color: 'var(--tg-hint)' }}>
            {pkg.track_number}
          </p>
        )}
        {pkg.updated_at && (
          <p className="text-[10px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>
            {new Date(pkg.updated_at).toLocaleDateString(dateLocale)}
          </p>
        )}
      </div>
      <div className="flex flex-col items-end gap-1 flex-shrink-0">
        <StatusBadge status={pkg.status} />
        <ChevronRight size={14} style={{ color: 'var(--tg-hint)' }} />
      </div>
    </button>
  )
}
