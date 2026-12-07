import { useEffect, useState } from 'react'
import api from '../lib/api'
import Modal, { ModalActions } from './Modal'
import StatusBadge from './StatusBadge'
import { useT } from '../i18n/LanguageContext'

export const ADMIN_PKG_STATUSES = [
  'AWAITING_IU',
  'IU_STOCK',
  'IN_TRANSIT',
  'AT_PVZ',
  'READY_FOR_PICKUP',
  'ISSUED',
  'CANCELED',
  'PENDING',
  'PROBLEM',
]

export default function PackageStatusModal({ pkg, onClose, onSaved }) {
  const { t } = useT()
  const current = (pkg?.status || '').toUpperCase()
  const [picked, setPicked] = useState(current)
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState('')

  useEffect(() => {
    setPicked((pkg?.status || '').toUpperCase())
    setErr('')
  }, [pkg?.id, pkg?.status])

  const save = async () => {
    if (!pkg) return
    setSaving(true)
    setErr('')
    try {
      const res = await api.patch(`admin/packages/${pkg.id}/status`, { status: picked })
      onSaved?.(res)
      onClose?.()
    } catch (e) {
      setErr(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={!!pkg}
      onClose={() => !saving && onClose?.()}
      title={t('adm_status_edit')}
      noTabBar
      footer={
        <ModalActions
          onCancel={onClose}
          onConfirm={save}
          confirmLabel={saving ? t('adm_saving') : t('save')}
          loading={saving}
          disabled={saving || !picked}
        />
      }
    >
      {pkg && (
        <p className="font-mono text-sm font-semibold mb-3" style={{ color: 'var(--tg-text)' }}>
          {pkg.track_number}
        </p>
      )}
      <p className="text-xs mb-2" style={{ color: 'var(--tg-hint)' }}>{t('adm_status_hint')}</p>
      <div className="flex flex-col gap-1.5 mb-3">
        {ADMIN_PKG_STATUSES.map((st) => {
          const active = picked === st
          return (
            <button
              key={st}
              type="button"
              onClick={() => setPicked(st)}
              className="flex items-center justify-between rounded-xl px-3 py-2.5 text-left"
              style={{
                background: active ? 'var(--brand-blue)' : 'var(--tg-secondary-bg)',
                color: active ? '#fff' : 'var(--tg-text)',
                outline: current === st && !active ? '1px solid var(--border)' : 'none',
              }}
            >
              <StatusBadge status={st} />
              {current === st && (
                <span className="text-[11px] opacity-80">{t('adm_status_now')}</span>
              )}
            </button>
          )
        })}
      </div>
      {picked === 'ISSUED' && picked !== current && (
        <p className="text-xs mb-2" style={{ color: '#d97706' }}>{t('adm_status_issued_warn')}</p>
      )}
      {picked === 'READY_FOR_PICKUP' && picked !== current && (
        <p className="text-xs mb-2" style={{ color: 'var(--tg-hint)' }}>{t('adm_status_ready_hint')}</p>
      )}
      {err && <p className="text-xs mb-2" style={{ color: '#ef4444' }}>{err}</p>}
    </Modal>
  )
}
