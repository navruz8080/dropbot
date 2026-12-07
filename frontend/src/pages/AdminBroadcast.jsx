import { useMemo, useState } from 'react'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import useApi from '../hooks/useApi'
import api from '../lib/api'
import { useT } from '../i18n/LanguageContext'

const SEGMENTS = [
  { id: 'all', key: 'adm_bc_all' },
  { id: 'ru', key: 'adm_bc_ru' },
  { id: 'tj', key: 'adm_bc_tj' },
  { id: 'uz', key: 'adm_bc_uz' },
  { id: 'inactive', key: 'adm_bc_inactive' },
  { id: 'pvz', key: 'adm_bc_pvz' },
]

export default function AdminBroadcast() {
  const { t } = useT()
  const { data, loading, error: loadErr } = useApi('admin/broadcast')
  const [segment, setSegment] = useState('all')
  const [pvzId, setPvzId] = useState(null)
  const [text, setText] = useState('')
  const [photo, setPhoto] = useState(null)
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState('')
  const [flash, setFlash] = useState('')
  const [error, setError] = useState('')

  const counts = data?.counts || {}
  const pvz = data?.pvz || []
  const selectedPvz = pvz.find((p) => p.id === pvzId)

  const count = useMemo(() => {
    if (segment === 'pvz') return selectedPvz ? Number(selectedPvz.users_count || 0) : 0
    return Number(counts[segment] || 0)
  }, [segment, counts, selectedPvz])

  const buildForm = (withConfirm) => {
    const fd = new FormData()
    fd.append('segment', segment)
    if (segment === 'pvz' && pvzId) fd.append('pvz_id', String(pvzId))
    fd.append('text', text)
    if (withConfirm) fd.append('confirm', '1')
    if (photo) fd.append('photo', photo)
    return fd
  }

  const run = async (kind) => {
    if (!text.trim() && !photo) {
      setError(t('adm_bc_need_text'))
      return
    }
    if (segment === 'pvz' && !pvzId) {
      setError(t('adm_bc_need_pvz'))
      return
    }
    if (kind === 'send' && !confirming) {
      setConfirming(true)
      setError('')
      return
    }
    setBusy(kind)
    setError('')
    setFlash('')
    try {
      const path = kind === 'test' ? 'admin/broadcast/test' : 'admin/broadcast/send'
      const res = await api.post(path, buildForm(kind === 'send'), { timeout: 180000 })
      setFlash(t('adm_bc_done', { ok: res.sent, total: res.total }))
      setConfirming(false)
      if (kind === 'send') {
        setText('')
        setPhoto(null)
      }
    } catch (e) {
      setError(e.message || t('adm_bc_fail'))
    } finally {
      setBusy('')
    }
  }

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_broadcast')} subtitle={t('adm_bc_sub')} />
        <div className="px-4 flex flex-col gap-3">
          <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{t('adm_bc_hint')}</p>

          {loading && <Loader />}
          {(error || loadErr) && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {error || loadErr}
            </div>
          )}
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>{flash}</div>
          )}

          <div className="flex flex-wrap gap-2">
            {SEGMENTS.map(({ id, key }) => (
              <button
                key={id}
                type="button"
                onClick={() => {
                  setSegment(id)
                  setConfirming(false)
                  if (id !== 'pvz') setPvzId(null)
                }}
                className="px-3 py-1.5 rounded-full text-xs font-semibold"
                style={segment === id
                  ? { background: 'var(--brand-blue)', color: '#fff' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
              >
                {t(key)}
                {id !== 'pvz' && counts[id] != null ? ` · ${counts[id]}` : ''}
              </button>
            ))}
          </div>

          {segment === 'pvz' && (
            <div className="flex flex-col gap-2">
              {pvz.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => { setPvzId(p.id); setConfirming(false) }}
                  className="rounded-xl px-4 py-3 text-left text-sm"
                  style={pvzId === p.id
                    ? { background: 'var(--brand-blue)', color: '#fff' }
                    : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                >
                  {p.name}
                  <span className="text-xs opacity-80 ml-2">{p.users_count}</span>
                </button>
              ))}
            </div>
          )}

          <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
            {t('adm_bc_count', { n: count })}
          </p>

          <textarea
            value={text}
            onChange={(e) => { setText(e.target.value); setConfirming(false) }}
            placeholder={t('adm_bc_text_ph')}
            rows={6}
            maxLength={photo ? 1024 : 4096}
            className="w-full rounded-xl px-3 py-3 text-sm outline-none resize-none"
            style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
          />

          <label className="rounded-xl px-4 py-3 text-sm" style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}>
            <span className="block text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_bc_photo')}</span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp,image/gif"
              onChange={(e) => {
                setPhoto(e.target.files?.[0] || null)
                setConfirming(false)
              }}
            />
            {photo && (
              <span className="block text-xs mt-1" style={{ color: 'var(--tg-hint)' }}>{photo.name}</span>
            )}
          </label>

          {busy && (
            <p className="text-xs" style={{ color: 'var(--tg-hint)' }}>{t('adm_bc_sending')}</p>
          )}

          <button
            type="button"
            disabled={!!busy}
            onClick={() => run('test')}
            className="rounded-xl px-4 py-3 text-sm font-semibold disabled:opacity-50"
            style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
          >
            {t('adm_bc_test')}
          </button>
          <button
            type="button"
            disabled={!!busy || count < 1}
            onClick={() => run('send')}
            className="rounded-xl px-4 py-3.5 text-sm font-semibold text-white disabled:opacity-50"
            style={{ background: confirming ? '#d97706' : 'var(--brand-blue)' }}
          >
            {confirming ? t('adm_bc_confirm', { n: count }) : t('send')}
          </button>
        </div>
      </div>
    </AdminGate>
  )
}
