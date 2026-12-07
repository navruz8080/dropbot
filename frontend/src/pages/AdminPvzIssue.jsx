import { useEffect, useRef, useState } from 'react'
import { Navigate, useSearchParams } from 'react-router-dom'
import { Search } from 'lucide-react'
import api from '../lib/api'
import useAdminPvz from '../hooks/useAdminPvz'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import PvzBar from '../components/PvzBar'
import StatusBadge from '../components/StatusBadge'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useT } from '../i18n/LanguageContext'

function parseKg(v) {
  const n = parseFloat(String(v ?? '').replace(',', '.'))
  return Number.isFinite(n) ? n : 0
}

export default function AdminPvzIssue() {
  const { t } = useT()
  const [params] = useSearchParams()
  const { pvzId, pvz, loading: pvzLoading } = useAdminPvz()
  const [q, setQ] = useState('')
  const [users, setUsers] = useState([])
  const [searching, setSearching] = useState(false)
  const [card, setCard] = useState(null)
  const [loadingCard, setLoadingCard] = useState(false)
  const [pick, setPick] = useState(null)
  const [bulk, setBulk] = useState(false)
  const [weight, setWeight] = useState('')
  const [debit, setDebit] = useState('0')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [flash, setFlash] = useState('')
  const seq = useRef(0)
  const queryLoaded = useRef(false)

  const loadUser = async (userId) => {
    setLoadingCard(true)
    setError('')
    try {
      const res = await api.get(`admin/pvz/${pvzId}/issue/user/${userId}`)
      setCard(res)
      setQ('')
      setUsers([])
    } catch (e) {
      setError(e.message || t('adm_err_search'))
    } finally {
      setLoadingCard(false)
    }
  }

  useEffect(() => {
    if (!pvzId || queryLoaded.current) return
    const uid = Number(params.get('user') || 0)
    if (uid > 0) {
      queryLoaded.current = true
      loadUser(uid)
    }
  }, [pvzId, params])

  useEffect(() => {
    const term = q.trim()
    if (!term || card) {
      if (!term) setUsers([])
      return
    }
    setSearching(true)
    const n = ++seq.current
    const timer = setTimeout(async () => {
      try {
        const res = await api.get('admin/users/search', { params: { q: term } })
        if (n !== seq.current) return
        setUsers(res || [])
      } catch (e) {
        if (n !== seq.current) return
        setUsers([])
        setError(e.message || t('adm_err_search'))
      } finally {
        if (n === seq.current) setSearching(false)
      }
    }, 220)
    return () => { clearTimeout(timer); seq.current += 1 }
  }, [q, card, t])

  const openIssue = (p) => {
    setPick(p)
    setBulk(false)
    setWeight(p.weight ? String(p.weight) : '')
    setDebit('0')
    setError('')
  }

  const openBulk = () => {
    if (!card?.ready?.length) return
    const known = card.ready.reduce((s, p) => s + Number(p.weight || 0), 0)
    setWeight(known > 0 ? String(known) : '')
    setDebit('0')
    setPick(null)
    setBulk(true)
    setError('')
  }

  const confirmIssue = async () => {
    if (!pick) return
    const w = parseKg(weight)
    if (!(w > 0)) {
      setError(t('adm_pvz_err_weight'))
      return
    }
    setSaving(true)
    setError('')
    try {
      await api.post(`admin/pvz/${pvzId}/packages/${pick.id}/weight`, { weight: w })
      const d = parseKg(debit)
      const res = await api.post(`admin/pvz/${pvzId}/packages/${pick.id}/issue`, { bonus_debit_kg: d })
      setFlash(res.message || t('adm_pvz_issued'))
      setPick(null)
      await loadUser(card.user.user_id)
    } catch (e) {
      setError(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  const confirmBulk = async () => {
    if (!card?.ready?.length) return
    const w = parseKg(weight)
    if (!(w > 0)) {
      setError(t('adm_pvz_err_weight'))
      return
    }
    setSaving(true)
    setError('')
    try {
      const res = await api.post(`admin/pvz/${pvzId}/issue/user/${card.user.user_id}`, {
        weight: w,
        bonus_debit_kg: parseKg(debit),
        package_ids: card.ready.map((p) => p.id),
      })
      setFlash(res.message || t('adm_pvz_issued_all', { n: res.issued_count || card.ready.length }))
      setBulk(false)
      await loadUser(card.user.user_id)
    } catch (e) {
      setError(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  if (pvzLoading) return <Loader full />
  if (!pvzId) return <Navigate to="/admin/pvz" replace />

  const maxDebit = pick && card
    ? Math.min(Number(card.user.bonus_balance || 0), parseKg(weight))
    : 0
  const maxBulkDebit = card
    ? Math.min(Number(card.user.bonus_balance || 0), parseKg(weight))
    : 0

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_pvz_issue')} subtitle={t('adm_pvz_issue_sub')} back="/admin/pvz" />
        <PvzBar pvz={pvz} />
        <div className="px-4 flex flex-col gap-3">
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>{flash}</div>
          )}
          {error && !pick && !bulk && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error}</div>
          )}

          {!card && (
            <>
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
              {searching && <p className="text-xs" style={{ color: 'var(--tg-hint)' }}>{t('adm_searching')}</p>}
              {users.map((u) => (
                <button
                  key={u.user_id}
                  type="button"
                  onClick={() => loadUser(u.user_id)}
                  className="text-left rounded-xl px-3 py-2.5"
                  style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                >
                  <p className="text-sm font-semibold">
                    {u.user_code ? `${u.user_code} · ` : ''}{u.full_name || u.user_id}
                  </p>
                  <p className="text-[11px] opacity-70">{u.phone || ''} · ID {u.user_id}</p>
                </button>
              ))}
            </>
          )}

          {loadingCard && <Loader />}

          {card && (
            <>
              <div className="card p-4">
                <p className="font-bold" style={{ color: 'var(--tg-text)' }}>
                  {card.user.user_code ? `${card.user.user_code} · ` : ''}{card.user.full_name}
                </p>
                <p className="text-xs mt-1" style={{ color: 'var(--tg-hint)' }}>
                  {card.user.phone || '—'} · {t('adm_user_bonus')}: {Number(card.user.bonus_balance || 0).toFixed(2)} кг
                </p>
                <button type="button" className="text-xs mt-2" style={{ color: 'var(--brand-blue)' }}
                  onClick={() => { setCard(null); setQ('') }}>
                  {t('adm_pvz_other_user')}
                </button>
              </div>

              <div className="flex items-center justify-between gap-2">
                <p className="section-title mb-0">{t('adm_pvz_ready')}</p>
                {card.ready?.length > 0 && (
                  <button
                    type="button"
                    onClick={openBulk}
                    className="px-3 py-1.5 rounded-full text-xs font-semibold text-white"
                    style={{ background: 'var(--brand-blue)' }}
                  >
                    {t('adm_pvz_issue_all', { n: card.ready.length })}
                  </button>
                )}
              </div>
              {!card.ready?.length && (
                <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_no_ready')}</p>
              )}
              {card.ready.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => openIssue(p)}
                  className="text-left rounded-xl px-3 py-2.5"
                  style={{ background: 'var(--tg-secondary-bg)' }}
                >
                  <p className="font-mono text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>{p.track_number}</p>
                  <div className="flex gap-2 mt-1 items-center">
                    <StatusBadge status={p.status} />
                    <span className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>
                      {p.shelf_name || '—'}{p.weight ? ` · ${p.weight} кг` : ''}
                    </span>
                  </div>
                </button>
              ))}

              {!!card.waiting?.length && (
                <>
                  <p className="section-title mt-1">{t('adm_pvz_waiting_shelf')}</p>
                  {card.waiting.map((p) => (
                    <div key={p.id} className="rounded-xl px-3 py-2.5 opacity-70" style={{ background: 'var(--tg-secondary-bg)' }}>
                      <p className="font-mono text-sm" style={{ color: 'var(--tg-text)' }}>{p.track_number}</p>
                      <StatusBadge status={p.status} />
                    </div>
                  ))}
                </>
              )}
            </>
          )}
        </div>

        <Modal
          open={!!pick}
          onClose={() => !saving && setPick(null)}
          title={t('adm_pvz_issue')}
          noTabBar
          footer={
            <ModalActions
              onCancel={() => setPick(null)}
              onConfirm={confirmIssue}
              confirmLabel={saving ? t('adm_saving') : t('adm_pvz_issue_ok')}
              loading={saving}
            />
          }
        >
          <p className="font-mono text-sm font-bold mb-3" style={{ color: 'var(--tg-text)' }}>{pick?.track_number}</p>
          <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_weight')}</p>
          <input
            type="text"
            inputMode="decimal"
            value={weight}
            onChange={(e) => setWeight(e.target.value)}
            className="w-full rounded-xl px-3 py-3 text-sm outline-none mb-3"
            style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
          />
          <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>
            {t('adm_pvz_debit')} (max {maxDebit.toFixed(2)})
          </p>
          <input
            type="text"
            inputMode="decimal"
            value={debit}
            onChange={(e) => setDebit(e.target.value)}
            className="w-full rounded-xl px-3 py-3 text-sm outline-none mb-2"
            style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
          />
          {error && <p className="text-xs mb-2" style={{ color: '#ef4444' }}>{error}</p>}
        </Modal>

        <Modal
          open={bulk}
          onClose={() => !saving && setBulk(false)}
          title={t('adm_pvz_issue_all', { n: card?.ready?.length || 0 })}
          noTabBar
          footer={
            <ModalActions
              onCancel={() => setBulk(false)}
              onConfirm={confirmBulk}
              confirmLabel={saving ? t('adm_saving') : t('adm_pvz_issue_ok')}
              loading={saving}
            />
          }
        >
          <p className="text-xs mb-3" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_issue_all_hint')}</p>
          <div className="rounded-xl px-3 py-2.5 mb-3" style={{ background: 'var(--tg-secondary-bg)' }}>
            {(card?.ready || []).map((p) => (
              <p key={p.id} className="font-mono text-xs py-0.5" style={{ color: 'var(--tg-text)' }}>
                {p.track_number}{p.shelf_name ? ` · ${p.shelf_name}` : ''}
              </p>
            ))}
          </div>
          <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_issue_all_total')}</p>
          <input
            type="text"
            inputMode="decimal"
            value={weight}
            onChange={(e) => setWeight(e.target.value)}
            className="w-full rounded-xl px-3 py-3 text-sm outline-none mb-3"
            style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
          />
          <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>
            {t('adm_pvz_debit')} (max {maxBulkDebit.toFixed(2)})
          </p>
          <input
            type="text"
            inputMode="decimal"
            value={debit}
            onChange={(e) => setDebit(e.target.value)}
            className="w-full rounded-xl px-3 py-3 text-sm outline-none mb-2"
            style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
          />
          {error && <p className="text-xs mb-2" style={{ color: '#ef4444' }}>{error}</p>}
        </Modal>
      </div>
    </AdminGate>
  )
}
