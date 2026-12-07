import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Copy } from 'lucide-react'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import StatusBadge from '../components/StatusBadge'
import PackageStatusModal from '../components/PackageStatusModal'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useT } from '../i18n/LanguageContext'
import { formatBoxPkgRange } from '../lib/boxPkgRange'

export default function AdminBox() {
  const { boxId } = useParams()
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { data: box, loading, error, reload } = useApi(boxId ? `admin/boxes/${boxId}` : null)
  const [confirm, setConfirm] = useState(null)
  const [saving, setSaving] = useState(false)
  const [flash, setFlash] = useState('')
  const [err, setErr] = useState('')
  const [statusPkg, setStatusPkg] = useState(null)

  const runAction = async () => {
    if (!box || !confirm) return
    setSaving(true)
    setErr('')
    try {
      const path = confirm === 'close'
        ? `admin/boxes/${box.id}/close`
        : `admin/boxes/${box.id}/dispatch`
      const res = await api.post(path)
      setFlash(res.message || (confirm === 'close' ? t('adm_box_closed') : t('adm_box_sent')))
      setConfirm(null)
      await reload()
    } catch (e) {
      setErr(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  const copy = (text) => {
    if (!text) return
    try {
      navigator.clipboard?.writeText(String(text))
      setFlash(t('copied'))
    } catch (_) {}
  }

  if (loading) return <Loader full />

  const st = (box?.status || '').toUpperCase()
  const canClose = st === 'OPEN'
  const canDispatch = st === 'CLOSED'

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader
          title={box?.box_code || t('adm_hub_boxes')}
          subtitle={box?.pvz_name || box?.pvz_prefix || ''}
          back="/admin/boxes"
        />

        <div className="px-4 flex flex-col gap-3">
          {(error || err) && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {error || err}
            </div>
          )}
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>
              {flash}
            </div>
          )}

          {box && (
            <>
              <div className="card p-4">
                <div className="flex items-center justify-between gap-2">
                  <p className="font-mono text-lg font-bold" style={{ color: 'var(--tg-text)' }}>{box.box_code}</p>
                  <StatusBadge status={box.status} />
                </div>
                <p className="text-xs mt-2" style={{ color: 'var(--tg-hint)' }}>
                  {box.pvz_prefix ? `${box.pvz_prefix} · ` : ''}{box.pvz_name || '—'}
                </p>
                <p className="text-sm mt-2" style={{ color: 'var(--tg-text)' }}>
                  {t('adm_box_cnt', { n: box.packages_count || 0 })}
                  {formatBoxPkgRange(box.packages_from, box.packages_to, dateLocale)
                    ? ` · ${formatBoxPkgRange(box.packages_from, box.packages_to, dateLocale)}`
                    : ''}
                  {box.weight_kg ? ` · ${Number(box.weight_kg).toFixed(2)} кг` : ''}
                </p>
              </div>

              {(canClose || canDispatch) && (
                <div className="flex gap-2">
                  {canClose && (
                    <button
                      type="button"
                      onClick={() => setConfirm('close')}
                      className="flex-1 py-3 rounded-xl text-sm font-semibold"
                      style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                    >
                      {t('adm_box_close')}
                    </button>
                  )}
                  {canDispatch && (
                    <button
                      type="button"
                      onClick={() => setConfirm('dispatch')}
                      className="flex-1 py-3 rounded-xl text-sm font-semibold text-white"
                      style={{ background: 'var(--brand-blue)' }}
                    >
                      {t('adm_box_dispatch')}
                    </button>
                  )}
                </div>
              )}

              <p className="section-title mt-1">{t('adm_box_contents')}</p>
              {!box.packages?.length && (
                <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_box_no_pkg')}</p>
              )}
              <div className="flex flex-col gap-1.5">
                {(box.packages || []).map((p) => (
                  <div
                    key={p.id}
                    className="rounded-xl px-3 py-2.5"
                    style={{ background: 'var(--tg-secondary-bg)' }}
                  >
                    <div className="flex items-start gap-2">
                      <button
                        type="button"
                        className="flex-1 min-w-0 text-left"
                        onClick={() => p.user_id && navigate(`/admin/users/${p.user_id}`)}
                      >
                        <p className="font-mono text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
                          {p.track_number}
                        </p>
                        <p className="text-[11px] mt-1 truncate" style={{ color: 'var(--tg-hint)' }}>
                          {p.user_code ? `${p.user_code} · ` : ''}{p.full_name || p.user_id || '—'}
                        </p>
                      </button>
                      <button
                        type="button"
                        onClick={() => copy(p.track_number)}
                        className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
                        style={{ background: 'var(--tg-bg)', color: 'var(--tg-hint)' }}
                      >
                        <Copy size={14} />
                      </button>
                    </div>
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 mt-1.5">
                      <StatusBadge status={p.status} onClick={() => setStatusPkg(p)} />
                      {p.weight ? (
                        <span className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>{p.weight} кг</span>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>

        <PackageStatusModal
          pkg={statusPkg}
          onClose={() => setStatusPkg(null)}
          onSaved={(res) => {
            setFlash(res?.unchanged ? t('adm_status_same') : t('adm_status_saved'))
            reload()
          }}
        />

        <Modal
          open={!!confirm}
          onClose={() => !saving && setConfirm(null)}
          title={confirm === 'dispatch' ? t('adm_box_dispatch') : t('adm_box_close')}
          noTabBar
          footer={
            <ModalActions
              onCancel={() => setConfirm(null)}
              onConfirm={runAction}
              confirmLabel={saving ? t('adm_saving') : t('adm_confirm_ok')}
              loading={saving}
            />
          }
        >
          <p className="text-sm pb-3" style={{ color: 'var(--tg-text)' }}>
            {confirm === 'dispatch'
              ? t('adm_box_dispatch_hint', { code: box?.box_code, n: box?.packages_count || 0 })
              : t('adm_box_close_hint', { code: box?.box_code })}
          </p>
        </Modal>
      </div>
    </AdminGate>
  )
}
