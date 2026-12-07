import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Plus, Search } from 'lucide-react'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import StatusBadge from '../components/StatusBadge'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useT } from '../i18n/LanguageContext'
import { formatBoxPkgRange } from '../lib/boxPkgRange'

const TABS = [
  { key: 'OPEN', tKey: 'adm_box_open_tab' },
  { key: 'CLOSED', tKey: 'adm_box_closed_tab' },
  { key: 'IN_TRANSIT', tKey: 'adm_box_transit_tab' },
  { key: 'AT_PVZ', tKey: 'adm_box_atpvz_tab' },
]

export default function AdminBoxes() {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { data: pvzList } = useApi('admin/pvz')
  const [status, setStatus] = useState('OPEN')
  const [pvzId, setPvzId] = useState(null)
  const [q, setQ] = useState('')
  const [boxes, setBoxes] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [openModal, setOpenModal] = useState(false)
  const [pickPvz, setPickPvz] = useState(null)
  const [saving, setSaving] = useState(false)
  const seq = useRef(0)

  useEffect(() => {
    const n = ++seq.current
    const term = q.trim()
    const timer = setTimeout(async () => {
      setLoading(true)
      try {
        const res = await api.get('admin/boxes', {
          params: {
            status: term ? 'ALL' : status,
            q: term || undefined,
            pvz_id: pvzId || undefined,
          },
        })
        if (n !== seq.current) return
        setBoxes(res || [])
        setError('')
      } catch (e) {
        if (n !== seq.current) return
        setBoxes([])
        setError(e.message || t('error_load'))
      } finally {
        if (n === seq.current) setLoading(false)
      }
    }, term ? 220 : 0)
    return () => {
      clearTimeout(timer)
      seq.current += 1
    }
  }, [status, pvzId, q, t])

  const openBox = async () => {
    if (!pickPvz) return
    setSaving(true)
    try {
      const res = await api.post('admin/boxes/open', { pvz_id: pickPvz })
      setOpenModal(false)
      if (res.box?.id) navigate(`/admin/boxes/${res.box.id}`)
    } catch (e) {
      setError(e.message || t('adm_box_err_open'))
    } finally {
      setSaving(false)
    }
  }

  const pvz = pvzList || []

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader
          title={t('adm_hub_boxes')}
          subtitle={t('adm_box_sub')}
          action={
            <button
              type="button"
              onClick={() => { setPickPvz(null); setOpenModal(true) }}
              className="icon-btn-primary w-9 h-9 rounded-xl flex items-center justify-center"
            >
              <Plus size={18} color="#fff" />
            </button>
          }
        />

        <div className="px-4 flex flex-col gap-3">
          <div className="relative">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--tg-hint)' }} />
            <input
              type="search"
              value={q}
              placeholder={t('adm_box_search')}
              onChange={(e) => setQ(e.target.value)}
              className="w-full rounded-xl pl-9 pr-3 py-3 text-sm outline-none"
              style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
            />
          </div>

          <div className="flex gap-1.5 overflow-x-auto no-scrollbar">
            {TABS.map(({ key, tKey }) => (
              <button
                key={key}
                type="button"
                onClick={() => setStatus(key)}
                className="px-3 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap"
                style={status === key && !q.trim()
                  ? { background: 'var(--brand-blue)', color: '#fff' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
              >
                {t(tKey)}
              </button>
            ))}
          </div>

          {pvz.length > 1 && (
            <div className="flex gap-1.5 overflow-x-auto no-scrollbar">
              <Chip active={!pvzId} onClick={() => setPvzId(null)}>{t('pkg_all')}</Chip>
              {pvz.map((p) => (
                <Chip key={p.id} active={pvzId === p.id} onClick={() => setPvzId(p.id)}>
                  {p.code_prefix || p.name || p.id}
                </Chip>
              ))}
            </div>
          )}

          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {error}
            </div>
          )}
          {loading && !boxes.length && <Loader />}
          {!loading && !boxes.length && (
            <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_box_empty')}</p>
          )}

          <div className="flex flex-col gap-1.5">
            {boxes.map((b) => (
              <button
                key={b.id}
                type="button"
                onClick={() => navigate(`/admin/boxes/${b.id}`)}
                className="text-left rounded-xl px-3 py-3"
                style={{ background: 'var(--tg-secondary-bg)' }}
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="font-mono text-sm font-bold" style={{ color: 'var(--tg-text)' }}>{b.box_code}</p>
                  <StatusBadge status={b.status} />
                </div>
                <p className="text-[11px] mt-1" style={{ color: 'var(--tg-hint)' }}>
                  {b.pvz_prefix || b.pvz_name || '—'}
                  {' · '}
                  {t('adm_box_cnt', { n: b.packages_count || 0 })}
                  {(() => {
                    const range = formatBoxPkgRange(b.packages_from, b.packages_to, dateLocale)
                    return range ? ` · ${range}` : ''
                  })()}
                  {b.weight_kg ? ` · ${Number(b.weight_kg).toFixed(2)} кг` : ''}
                </p>
              </button>
            ))}
          </div>
        </div>

        <Modal
          open={openModal}
          onClose={() => !saving && setOpenModal(false)}
          title={t('adm_box_open_title')}
          noTabBar
          footer={
            <ModalActions
              onCancel={() => setOpenModal(false)}
              onConfirm={openBox}
              confirmLabel={saving ? t('adm_saving') : t('adm_box_open_ok')}
              loading={saving}
              disabled={!pickPvz || saving}
            />
          }
        >
          <p className="text-xs mb-2" style={{ color: 'var(--tg-hint)' }}>{t('adm_box_open_hint')}</p>
          <div className="flex flex-col gap-1.5 pb-2">
            {pvz.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setPickPvz(p.id)}
                className="text-left rounded-xl px-3 py-2.5"
                style={pickPvz === p.id
                  ? { background: 'var(--brand-blue)', color: '#fff' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
              >
                <p className="text-sm font-semibold">{p.code_prefix || p.name}</p>
                <p className="text-[11px] opacity-70">{p.name}</p>
              </button>
            ))}
          </div>
        </Modal>
      </div>
    </AdminGate>
  )
}

function Chip({ active, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="px-3 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap"
      style={active
        ? { background: 'var(--brand-blue)', color: '#fff' }
        : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
    >
      {children}
    </button>
  )
}
