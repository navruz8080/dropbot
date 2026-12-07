import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileSpreadsheet, Plus } from 'lucide-react'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import { useT } from '../i18n/LanguageContext'

function money(n, locale) {
  return Number(n || 0).toLocaleString(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function when(iso, locale) {
  if (!iso) return ''
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return String(iso).slice(0, 10)
  return date.toLocaleDateString(locale)
}

export default function AdminShipments() {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { data, loading, error } = useApi('admin/shipments')
  const [busy, setBusy] = useState(false)
  const [flash, setFlash] = useState('')
  const [err, setErr] = useState('')
  const items = Array.isArray(data) ? data : []

  const sendReport = async () => {
    setBusy(true)
    setErr('')
    setFlash('')
    try {
      await api.post('admin/shipments/report/send', {}, { timeout: 120000 })
      setFlash(t('adm_ship_report_done'))
    } catch (e) {
      setErr(e.message || t('adm_exp_fail'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_shipments')} subtitle={t('adm_ship_sub')} back="/admin" />
        <div className="px-4 flex flex-col gap-3">
          <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{t('adm_ship_intro')}</p>
          {(error || err) && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error || err}</div>
          )}
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>{flash}</div>
          )}

          <button
            type="button"
            onClick={() => navigate('/admin/shipments/new')}
            className="rounded-xl px-4 py-3.5 flex items-center gap-3 text-white"
            style={{ background: 'var(--brand-blue)' }}
          >
            <Plus size={18} />
            <span className="text-sm font-semibold">{t('adm_ship_new')}</span>
          </button>

          <button
            type="button"
            disabled={busy || !items.length}
            onClick={sendReport}
            className="rounded-xl px-4 py-3.5 flex items-center gap-3 disabled:opacity-50"
            style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
          >
            <FileSpreadsheet size={18} style={{ color: 'var(--brand-blue)' }} />
            <span className="flex-1 text-left text-sm font-semibold">{t('adm_ship_report')}</span>
          </button>

          {loading && !items.length && <Loader />}
          {!loading && !items.length && (
            <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_ship_empty')}</p>
          )}

          {items.map((item) => {
            const codes = (item.boxes || []).map((box) => box.box_code).filter(Boolean).join(', ')
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => navigate(`/admin/shipments/${item.id}`)}
                className="rounded-xl px-4 py-3 text-left"
                style={{ background: 'var(--tg-secondary-bg)' }}
              >
                <div className="flex items-baseline justify-between gap-3">
                  <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
                    {t('adm_ship_name', { n: item.id })}
                  </p>
                  <p className="text-sm font-bold" style={{ color: 'var(--tg-text)' }}>
                    {money(item.total, dateLocale)}
                  </p>
                </div>
                <p className="text-[11px] mt-1" style={{ color: 'var(--tg-hint)' }}>{when(item.created_at, dateLocale)}</p>
                <p className="text-xs mt-1.5 leading-relaxed" style={{ color: 'var(--tg-text)' }}>{codes || '—'}</p>
                <p className="text-[11px] mt-1" style={{ color: item.local_pending ? '#d97706' : 'var(--tg-hint)' }}>
                  {item.local_pending
                    ? t('adm_ship_pending')
                    : t('adm_ship_places_line', { n: item.places })}
                </p>
              </button>
            )
          })}
        </div>
      </div>
    </AdminGate>
  )
}
