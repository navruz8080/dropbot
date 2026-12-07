import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import useApi from '../hooks/useApi'
import api from '../lib/api'
import { useT } from '../i18n/LanguageContext'

const FILTERS = [
  { id: 'new', key: 'adm_svc_new' },
  { id: 'in_progress', key: 'adm_svc_work' },
  { id: 'done', key: 'adm_svc_done' },
  { id: 'cancelled', key: 'adm_svc_cancel' },
  { id: 'all', key: 'adm_svc_all' },
]

const STATUS_COLOR = {
  new: '#f59e0b',
  in_progress: '#2B5CE6',
  done: '#10b981',
  cancelled: '#ef4444',
}

export default function AdminServices() {
  const navigate = useNavigate()
  const { t, lang, dateLocale } = useT()
  const [filter, setFilter] = useState('new')
  const [busy, setBusy] = useState(0)
  const [flash, setFlash] = useState('')
  const [error, setError] = useState('')

  const params = useMemo(
    () => ({ status: filter, lang }),
    [filter, lang],
  )
  const { data, loading, error: loadErr, reload } = useApi('admin/services', params)
  const rows = data || []

  const setStatus = async (id, status) => {
    setBusy(id)
    setError('')
    setFlash('')
    try {
      await api.patch(`admin/services/${id}`, { status })
      setFlash(t('adm_svc_updated'))
      reload()
    } catch (e) {
      setError(e.message || t('adm_svc_fail'))
    } finally {
      setBusy(0)
    }
  }

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_services')} subtitle={t('adm_svc_sub')} />
        <div className="px-4 flex flex-col gap-3">
          <div className="flex gap-2 overflow-x-auto pb-1 -mx-1 px-1">
            {FILTERS.map(({ id, key }) => (
              <button
                key={id}
                type="button"
                onClick={() => setFilter(id)}
                className="px-3 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap"
                style={filter === id
                  ? { background: 'var(--brand-blue)', color: '#fff' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
              >
                {t(key)}
              </button>
            ))}
          </div>

          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>{flash}</div>
          )}
          {(error || loadErr) && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {error || loadErr}
            </div>
          )}

          {loading && <Loader />}

          {!loading && !rows.length && (
            <p className="text-sm text-center py-10" style={{ color: 'var(--tg-hint)' }}>{t('adm_svc_empty')}</p>
          )}

          {rows.map((r) => {
            const color = STATUS_COLOR[r.status] || 'var(--tg-hint)'
            const when = r.created_at
              ? new Date(r.created_at).toLocaleString(dateLocale, { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
              : ''
            const canWork = r.status === 'new'
            const canFinish = r.status === 'in_progress' || r.status === 'new'
            const canCancel = r.status === 'new' || r.status === 'in_progress'
            return (
              <div
                key={r.id}
                className="rounded-2xl p-4"
                style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
              >
                <div className="flex items-start justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => navigate(`/admin/users/${r.user_id}`)}
                    className="text-left min-w-0"
                  >
                    <p className="text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
                      {r.full_name || r.user_code || r.user_id}
                    </p>
                    <p className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>
                      {r.user_code ? `${r.user_code} · ` : ''}#{r.id}
                    </p>
                  </button>
                  <span
                    className="text-[10px] font-semibold px-2 py-0.5 rounded-full whitespace-nowrap"
                    style={{ background: color + '22', color }}
                  >
                    {r.status_label}
                  </span>
                </div>
                <p className="text-sm font-semibold mt-2" style={{ color: 'var(--tg-text)' }}>{r.service_name}</p>
                <p className="text-xs mt-1" style={{ color: 'var(--tg-hint)' }}>
                  {t('adm_svc_track')}: {r.track_number}
                </p>
                <p className="text-xs mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                  {t('adm_svc_sum', { n: Number(r.final_price || 0).toFixed(2) })}
                  {when ? ` · ${when}` : ''}
                </p>
                {r.comment && (
                  <p className="text-xs mt-2 leading-relaxed" style={{ color: 'var(--tg-text)' }}>
                    {t('adm_svc_comment')}: {r.comment}
                  </p>
                )}
                {(canWork || canFinish || canCancel) && (
                  <div className="flex gap-2 mt-3">
                    {canWork && (
                      <button
                        type="button"
                        disabled={busy === r.id}
                        onClick={() => setStatus(r.id, 'in_progress')}
                        className="flex-1 py-2 rounded-xl text-xs font-semibold text-white disabled:opacity-50"
                        style={{ background: '#2B5CE6' }}
                      >
                        {t('adm_svc_to_work')}
                      </button>
                    )}
                    {canFinish && (
                      <button
                        type="button"
                        disabled={busy === r.id}
                        onClick={() => setStatus(r.id, 'done')}
                        className="flex-1 py-2 rounded-xl text-xs font-semibold text-white disabled:opacity-50"
                        style={{ background: '#10b981' }}
                      >
                        {t('adm_svc_mark_done')}
                      </button>
                    )}
                    {canCancel && (
                      <button
                        type="button"
                        disabled={busy === r.id}
                        onClick={() => setStatus(r.id, 'cancelled')}
                        className="flex-1 py-2 rounded-xl text-xs font-semibold text-white disabled:opacity-50"
                        style={{ background: '#ef4444' }}
                      >
                        {t('adm_svc_mark_cancel')}
                      </button>
                    )}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </AdminGate>
  )
}
