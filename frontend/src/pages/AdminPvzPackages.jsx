import { useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { Search } from 'lucide-react'
import api from '../lib/api'
import useAdminPvz from '../hooks/useAdminPvz'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import PvzBar from '../components/PvzBar'
import StatusBadge from '../components/StatusBadge'
import PackageStatusModal from '../components/PackageStatusModal'
import Loader from '../components/Loader'
import { useT } from '../i18n/LanguageContext'

const TABS = [
  { key: '', tKey: 'pkg_all' },
  { key: 'AT_PVZ', tKey: 'st_AT_PVZ' },
  { key: 'READY_FOR_PICKUP', tKey: 'st_READY_FOR_PICKUP' },
]

export default function AdminPvzPackages() {
  const { t } = useT()
  const navigate = useNavigate()
  const { pvzId, pvz, loading: pvzLoading } = useAdminPvz()
  const [status, setStatus] = useState('')
  const [q, setQ] = useState('')
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [flash, setFlash] = useState('')
  const [statusPkg, setStatusPkg] = useState(null)
  const seq = useRef(0)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    if (!pvzId) return
    const n = ++seq.current
    const timer = setTimeout(async () => {
      setLoading(true)
      try {
        const res = await api.get(`admin/pvz/${pvzId}/packages`, {
          params: { status: status || undefined, q: q.trim() || undefined },
        })
        if (n !== seq.current) return
        setItems(res || [])
        setError('')
      } catch (e) {
        if (n !== seq.current) return
        setItems([])
        setError(e.message || t('error_load'))
      } finally {
        if (n === seq.current) setLoading(false)
      }
    }, q.trim() ? 220 : 0)
    return () => { clearTimeout(timer); seq.current += 1 }
  }, [pvzId, status, q, t, tick])

  if (pvzLoading) return <Loader full />
  if (!pvzId) return <Navigate to="/admin/pvz" replace />

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_pvz_list')} subtitle={t('adm_pvz_list_sub')} back="/admin/pvz" />
        <PvzBar pvz={pvz} />
        <div className="px-4 flex flex-col gap-3">
          <div className="relative">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--tg-hint)' }} />
            <input
              type="search"
              value={q}
              placeholder={t('adm_users_ph')}
              onChange={(e) => setQ(e.target.value)}
              className="w-full rounded-xl pl-9 pr-3 py-3 text-sm outline-none"
              style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
            />
          </div>
          <div className="flex gap-1.5 overflow-x-auto no-scrollbar">
            {TABS.map(({ key, tKey }) => (
              <button
                key={key || 'all'}
                type="button"
                onClick={() => setStatus(key)}
                className="px-3 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap"
                style={status === key
                  ? { background: 'var(--brand-blue)', color: '#fff' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
              >
                {t(tKey)}
              </button>
            ))}
          </div>
          <p className="text-[11px] -mt-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_status_tap')}</p>
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error}</div>
          )}
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>{flash}</div>
          )}
          {loading && !items.length && <Loader />}
          {!loading && !items.length && (
            <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_no_pkg')}</p>
          )}
          {items.map((p) => (
            <div
              key={p.id}
              className="rounded-xl px-3 py-2.5"
              style={{ background: 'var(--tg-secondary-bg)' }}
            >
              <button
                type="button"
                onClick={() => p.user_id && navigate(`/admin/users/${p.user_id}`)}
                className="text-left w-full"
              >
                <p className="font-mono text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>{p.track_number}</p>
                <p className="text-[11px] mt-1" style={{ color: 'var(--tg-hint)' }}>
                  {p.user_code ? `${p.user_code} · ` : ''}{p.full_name || p.user_id || '—'}
                </p>
              </button>
              <div className="flex flex-wrap gap-2 mt-1.5 items-center">
                <StatusBadge status={p.status} onClick={() => setStatusPkg(p)} />
                {p.shelf_name && <span className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>{p.shelf_name}</span>}
                {p.box_code && <span className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>{p.box_code}</span>}
              </div>
            </div>
          ))}
        </div>
        <PackageStatusModal
          pkg={statusPkg}
          onClose={() => setStatusPkg(null)}
          onSaved={(res) => {
            setFlash(res?.unchanged ? t('adm_status_same') : t('adm_status_saved'))
            setTick((n) => n + 1)
          }}
        />
      </div>
    </AdminGate>
  )
}
