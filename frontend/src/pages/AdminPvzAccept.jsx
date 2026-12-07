import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import useAdminPvz from '../hooks/useAdminPvz'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import PvzBar from '../components/PvzBar'
import StatusBadge from '../components/StatusBadge'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useT } from '../i18n/LanguageContext'
import { formatBoxPkgRange } from '../lib/boxPkgRange'

export default function AdminPvzAccept() {
  const { t, dateLocale } = useT()
  const { pvzId, pvz, loading: pvzLoading } = useAdminPvz()
  const { data, loading, error, reload } = useApi(pvzId ? `admin/pvz/${pvzId}/in-transit` : null)
  const [pick, setPick] = useState(null)
  const [saving, setSaving] = useState(false)
  const [flash, setFlash] = useState('')
  const [err, setErr] = useState('')

  if (pvzLoading) return <Loader full />
  if (!pvzId) return <Navigate to="/admin/pvz" replace />

  const accept = async () => {
    if (!pick) return
    setSaving(true)
    setErr('')
    try {
      const res = await api.post(`admin/pvz/${pvzId}/boxes/${pick.id}/accept`)
      setFlash(res.message || t('adm_pvz_accepted'))
      setPick(null)
      await reload()
    } catch (e) {
      setErr(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  const boxes = data || []

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_pvz_accept')} subtitle={t('adm_pvz_accept_sub')} back="/admin/pvz" />
        <PvzBar pvz={pvz} />
        <div className="px-4 flex flex-col gap-3">
          {(error || err) && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {error || err}
            </div>
          )}
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>{flash}</div>
          )}
          {loading && <Loader />}
          {!loading && !boxes.length && (
            <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_no_transit')}</p>
          )}
          {boxes.map((b) => (
            <button
              key={b.id}
              type="button"
              onClick={() => setPick(b)}
              className="text-left rounded-xl px-3 py-3"
              style={{ background: 'var(--tg-secondary-bg)' }}
            >
              <div className="flex items-center justify-between gap-2">
                <p className="font-mono text-sm font-bold" style={{ color: 'var(--tg-text)' }}>{b.box_code}</p>
                <StatusBadge status={b.status} />
              </div>
              <p className="text-[11px] mt-1" style={{ color: 'var(--tg-hint)' }}>
                {t('adm_box_cnt', { n: b.packages_count || 0 })}
                {formatBoxPkgRange(b.packages_from, b.packages_to, dateLocale)
                  ? ` · ${formatBoxPkgRange(b.packages_from, b.packages_to, dateLocale)}`
                  : ''}
              </p>
            </button>
          ))}
        </div>

        <Modal
          open={!!pick}
          onClose={() => !saving && setPick(null)}
          title={t('adm_pvz_accept')}
          noTabBar
          footer={
            <ModalActions
              onCancel={() => setPick(null)}
              onConfirm={accept}
              confirmLabel={saving ? t('adm_saving') : t('adm_confirm_ok')}
              loading={saving}
            />
          }
        >
          <p className="text-sm pb-3" style={{ color: 'var(--tg-text)' }}>
            {t('adm_pvz_accept_hint', { code: pick?.box_code, n: pick?.packages_count || 0 })}
          </p>
        </Modal>
      </div>
    </AdminGate>
  )
}
