import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Search, Package } from 'lucide-react'
import api from '../lib/api'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import StatusBadge from '../components/StatusBadge'
import { useT } from '../i18n/LanguageContext'

export default function AdminUsers() {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const [q, setQ] = useState('')
  const [users, setUsers] = useState([])
  const [packages, setPackages] = useState([])
  const [searching, setSearching] = useState(false)
  const [error, setError] = useState('')
  const seq = useRef(0)
  const inputRef = useRef(null)

  useEffect(() => {
    setTimeout(() => inputRef.current?.focus(), 200)
  }, [])

  useEffect(() => {
    const term = q.trim()
    if (term.length < 1) {
      seq.current += 1
      setUsers([])
      setPackages([])
      setSearching(false)
      setError('')
      return
    }
    setSearching(true)
    const n = ++seq.current
    const timer = setTimeout(async () => {
      try {
        const userReq = api.get('admin/users/search', { params: { q: term } })
        const pkgReq = term.length >= 3
          ? api.get('admin/packages/search', { params: { q: term } })
          : Promise.resolve([])
        const [uRes, pRes] = await Promise.all([userReq, pkgReq])
        if (n !== seq.current) return
        setUsers(uRes || [])
        setPackages(pRes || [])
        setError('')
      } catch (e) {
        if (n !== seq.current) return
        setUsers([])
        setPackages([])
        setError(e.message || t('adm_err_search'))
      } finally {
        if (n === seq.current) setSearching(false)
      }
    }, 220)
    return () => {
      clearTimeout(timer)
      seq.current += 1
    }
  }, [q, t])

  const empty = !searching && q.trim() && !users.length && !packages.length

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_clients')} subtitle={t('adm_users_sub')} />

        <div className="px-4 flex flex-col gap-3">
          <div className="relative">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--tg-hint)' }} />
            <input
              ref={inputRef}
              type="search"
              value={q}
              placeholder={t('adm_users_ph')}
              onChange={(e) => setQ(e.target.value)}
              className="w-full rounded-xl pl-9 pr-3 py-3 text-sm outline-none"
              style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
            />
          </div>

          {searching && (
            <p className="text-xs" style={{ color: 'var(--tg-hint)' }}>{t('adm_searching')}</p>
          )}
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {error}
            </div>
          )}
          {empty && (
            <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('pkg_empty_search')}</p>
          )}

          {packages.length > 0 && (
            <div>
              <p className="text-[11px] mb-1.5" style={{ color: 'var(--tg-hint)' }}>{t('adm_tracks_found')}</p>
              <div className="flex flex-col gap-1.5">
                {packages.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => p.owner?.user_id && navigate(`/admin/users/${p.owner.user_id}`)}
                    className="text-left rounded-xl px-3 py-2.5"
                    style={{ background: 'var(--tg-secondary-bg)' }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-mono text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
                        {p.track_number}
                      </p>
                      <StatusBadge status={p.status} />
                    </div>
                    <p className="text-[11px] mt-0.5 truncate" style={{ color: 'var(--tg-hint)' }}>
                      {p.owner?.user_code ? `${p.owner.user_code} · ` : ''}
                      {p.owner?.full_name || p.owner?.user_id || '—'}
                      {p.created_at ? ` · ${formatPkgAdded(p.created_at, dateLocale)}` : ''}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {users.length > 0 && (
            <div>
              <p className="text-[11px] mb-1.5" style={{ color: 'var(--tg-hint)' }}>{t('adm_found')}</p>
              <div className="flex flex-col gap-1.5">
                {users.map((u) => (
                  <button
                    key={u.user_id}
                    type="button"
                    onClick={() => navigate(`/admin/users/${u.user_id}`)}
                    className="text-left rounded-xl px-3 py-2.5"
                    style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                  >
                    <p className="text-sm font-semibold truncate">
                      {u.user_code ? `${u.user_code} · ` : ''}{u.full_name || u.user_id}
                    </p>
                    <p className="text-[11px] opacity-70">
                      {u.phone ? `${u.phone} · ` : ''}ID {u.user_id}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )}

          {!q.trim() && (
            <div className="rounded-xl p-4 flex gap-2 items-start" style={{ background: 'var(--tg-secondary-bg)' }}>
              <Package size={16} className="flex-shrink-0 mt-0.5" style={{ color: 'var(--tg-hint)' }} />
              <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
                {t('adm_users_hint')}
              </p>
            </div>
          )}
        </div>
      </div>
    </AdminGate>
  )
}

function formatPkgAdded(iso, dateLocale) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleString(dateLocale, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
