import { useEffect, useRef, useState } from 'react'
import { useMotionLab } from '../motion/lab'
import { useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Tag, RefreshCw, CheckCircle, Circle, Package, Clock, Trash2, Copy } from 'lucide-react'
import useApi from '../hooks/useApi'
import StatusBadge from '../components/StatusBadge'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useToast } from '../components/ToastProvider'
import api from '../lib/api'
import { normalizeTrack } from '../lib/trackFormat'
import { copyText } from '../lib/copyText'
import { useT } from '../i18n/LanguageContext'
import PvzDoorCard from '../components/PvzDoorCard'
import { doorFromPackage } from '../lib/pvzDoor'
import LabStagger from '../motion/LabStagger'

const STEP_KEYS = ['AWAITING_IU', 'IU_STOCK', 'IN_TRANSIT', 'AT_PVZ', 'READY_FOR_PICKUP', 'ISSUED']
const OWN_STATUSES = new Set(['AWAITING_IU', 'PENDING'])
const ERR_KEYS = {
  locked: 'pkg_err_locked',
  conflict: 'pkg_err_dup',
  too_short: 'pkg_err_track_short',
  not_found: 'pkg_not_found',
}

function canEditOwnPackage(status) {
  const s = String(status || '').trim().toUpperCase()
  if (!s) return true
  if (OWN_STATUSES.has(s)) return true
  if (s.includes('ОЖИД')) return true
  return false
}

function stepIndex(status) {
  const i = STEP_KEYS.findIndex(s => s === status)
  if (i !== -1) return i
  const fallback = { PENDING: 0, IN_STOCK: 1, PROBLEM: 2, CANCELED: 0 }
  return fallback[status] ?? 0
}

export default function PackageDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { toast } = useToast()
  const { data: pkg, loading, error, reload } = useApi(`packages/${id}`)
  const { data: history } = useApi(`packages/${id}/history`)
  const [renaming, setRenaming] = useState(false)
  const [editingTrack, setEditingTrack] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [label, setLabel] = useState('')
  const [track, setTrack] = useState('')
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')
  const lab = useMotionLab()
  const railRef = useRef(null)
  const stepsRef = useRef(null)
  const railKey = pkg ? `${pkg.id}:${pkg.status}` : ''

  useEffect(() => {
    if (!lab || !railKey || !pkg) return undefined
    if (pkg.status === 'PROBLEM' || pkg.status === 'CANCELED') return undefined
    const index = stepIndex(pkg.status)
    const pct = (index / (STEP_KEYS.length - 1)) * 100
    let dead = false
    const jobs = []
    import('animejs').then(({ animate }) => {
      if (dead) return
      if (railRef.current) {
        railRef.current.style.height = '0%'
        jobs.push(animate(railRef.current, {
          height: `${pct}%`,
          duration: 680,
          ease: 'outCubic',
        }))
      }
      const dot = stepsRef.current?.querySelector(`[data-step="${index}"]`)
      if (dot) {
        jobs.push(animate(dot, {
          scale: [0.92, 1],
          duration: 420,
          ease: 'outCubic',
        }))
      }
    })
    return () => {
      dead = true
      jobs.forEach((job) => { try { job.cancel() } catch (_) {} })
    }
  }, [lab, railKey, pkg])

  if (loading) return <Loader full />
  if (!pkg) return (
    <div className="flex flex-col items-center justify-center min-h-screen gap-3 px-6" style={{ background: 'var(--tg-bg)' }}>
      <Package size={40} style={{ color: 'var(--tg-hint)' }} />
      <p className="font-medium" style={{ color: 'var(--tg-text)' }}>{t('pkg_not_found')}</p>
      {error && <p className="text-xs text-center" style={{ color: 'var(--tg-hint)' }}>{error}</p>}
      <button onClick={() => navigate('/packages')}
        className="mt-2 px-5 py-2 rounded-full text-sm font-semibold text-white"
        style={{ background: 'var(--brand-blue)' }}>
        {t('pkg_to_list')}
      </button>
    </div>
  )

  const currentStep = stepIndex(pkg.status)
  const displayTitle = pkg.custom_label || pkg.description || pkg.track_number
  const statusText = t(`st_${pkg.status}`)
  const statusDisplay = statusText === `st_${pkg.status}` ? (pkg.status_label || pkg.status) : statusText
  const canOwnEdit = canEditOwnPackage(pkg.status)
  const canRename = pkg.status !== 'ISSUED' && pkg.status !== 'CANCELED'
  const offPath = pkg.status === 'PROBLEM' || pkg.status === 'CANCELED'

  const copyTrack = async () => {
    if (!pkg.track_number) return
    await copyText(pkg.track_number)
    toast(t('copied'))
  }

  const mapErr = (e, fallback) => t(ERR_KEYS[e?.code] || fallback)

  const handleRename = async () => {
    if (!label.trim()) return
    setSaving(true)
    setFormError('')
    try {
      await api.patch(`packages/${id}/label`, { label: label.trim() })
      setRenaming(false); reload()
    } catch (e) {
      setFormError(e.message || t('pkg_err_edit'))
    } finally { setSaving(false) }
  }

  const handleEditTrack = async () => {
    const next = normalizeTrack(track)
    if (next.length < 3) {
      setFormError(t('pkg_err_track_short'))
      return
    }
    setSaving(true)
    setFormError('')
    try {
      await api.patch(`packages/${id}/track`, { new_track_number: next })
      setEditingTrack(false); reload()
    } catch (e) {
      setFormError(mapErr(e, 'pkg_err_edit'))
    } finally { setSaving(false) }
  }

  const handleDelete = async () => {
    setSaving(true)
    setFormError('')
    try {
      await api.delete(`packages/${id}`)
      setDeleting(false)
      toast(t('pkg_delete_ok'))
      navigate('/packages')
    } catch (e) {
      setFormError(mapErr(e, 'pkg_err_delete'))
    } finally { setSaving(false) }
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>

      <div className="flex items-center gap-3 px-4 pt-4 pb-3">
        <button onClick={() => navigate(-1)}
          className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0">
          <ArrowLeft size={18} style={{ color: 'var(--tg-text)' }} />
        </button>
        <div className="flex-1 min-w-0">
          <h1 className="text-lg font-bold truncate" style={{ color: 'var(--tg-text)' }}>
            {displayTitle}
          </h1>
          <p className="text-xs font-mono truncate mt-0.5" style={{ color: 'var(--tg-hint)' }}>
            {pkg.track_number}
          </p>
        </div>
        <button
          type="button"
          onClick={copyTrack}
          className="icon-btn rounded-xl flex items-center justify-center flex-shrink-0"
          aria-label={t('addr_copy')}
        >
          <Copy size={16} style={{ color: 'var(--brand-blue)' }} />
        </button>
        <StatusBadge status={pkg.status} />
      </div>

      <LabStagger className="px-4 flex flex-col gap-3" step={48}>

        {pkg.status === 'READY_FOR_PICKUP' && (
          <div data-lab=""><PvzDoorCard door={doorFromPackage(pkg)} /></div>
        )}

        {(canRename || canOwnEdit) && (
          <div data-lab="" className="flex flex-col gap-2">
            <div className="flex gap-2">
              {canRename && (
                <button onClick={() => { setFormError(''); setLabel(pkg.custom_label || ''); setRenaming(true) }}
                  className="flex-1 flex items-center justify-center gap-2 rounded-xl py-3.5 text-sm font-semibold"
                  style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}>
                  <Tag size={15} /> {t('pkg_rename')}
                </button>
              )}
              {canOwnEdit && (
                <button onClick={() => { setFormError(''); setTrack(pkg.track_number || ''); setEditingTrack(true) }}
                  className="flex-1 flex items-center justify-center gap-2 rounded-xl py-3.5 text-sm font-semibold"
                  style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}>
                  <RefreshCw size={15} /> {t('pkg_track_changed')}
                </button>
              )}
            </div>
            {canOwnEdit && (
              <button onClick={() => { setFormError(''); setDeleting(true) }}
                className="w-full flex items-center justify-center gap-2 rounded-xl py-3.5 text-sm font-semibold"
                style={{ background: '#ef44441a', color: '#ef4444' }}>
                <Trash2 size={15} /> {t('pkg_delete')}
              </button>
            )}
          </div>
        )}

        {offPath ? (
          <div data-lab="" className="card p-4">
            <p className="section-title mb-1">{t('pkg_status')}</p>
            <p className="text-base font-semibold" style={{ color: pkg.status === 'PROBLEM' ? '#ef4444' : 'var(--tg-text)' }}>
              {statusDisplay}
            </p>
            <button
              type="button"
              onClick={() => navigate('/support#statuses')}
              className="mt-2 text-sm font-semibold text-left"
              style={{ color: 'var(--brand-blue)' }}
            >
              {t('guide_open')}
            </button>
          </div>
        ) : (
        <div data-lab="" className="card p-4">
          <p className="section-title mb-4">{t('pkg_path')}</p>
          <div className="relative">
            <div className="absolute left-4 top-4 bottom-4 w-0.5" style={{ background: 'var(--border)' }} />
            <div
              ref={railRef}
              className="absolute left-4 top-4 w-0.5"
              style={{
                background: 'var(--brand-blue)',
                height: lab ? 0 : `${(currentStep / (STEP_KEYS.length - 1)) * 100}%`,
                maxHeight: '100%',
              }}
            />
            <div ref={stepsRef} className="flex flex-col gap-4">
              {STEP_KEYS.map((stepKey, i) => (
                <div key={stepKey} className="flex items-center gap-3 relative">
                  <div data-step={i} className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 z-10 ${i <= currentStep ? 'pkg-step-on' : ''}`}
                       style={{
                         background: i <= currentStep ? 'var(--brand-blue)' : 'var(--tg-secondary-bg)',
                         border: `2px solid ${i <= currentStep ? 'var(--brand-blue)' : 'var(--border)'}`,
                       }}>
                    {i <= currentStep
                      ? <CheckCircle size={16} color="#fff" />
                      : <Circle size={14} style={{ color: 'var(--tg-hint)' }} />
                    }
                  </div>
                  <span className="text-sm font-medium"
                        style={{ color: i <= currentStep ? 'var(--tg-text)' : 'var(--tg-hint)' }}>
                    {t(`step_${stepKey}`)}
                  </span>
                </div>
              ))}
            </div>
          </div>
          <button
            type="button"
            onClick={() => navigate('/support#statuses')}
            className="mt-4 text-sm font-semibold text-left"
            style={{ color: 'var(--brand-blue)' }}
          >
            {t('guide_open')}
          </button>
        </div>
        )}

        {pkg.description && (
          <div data-lab="" className="card p-4">
            <p className="section-title mb-2">{t('pkg_desc')}</p>
            <p className="text-sm leading-relaxed whitespace-pre-wrap" style={{ color: 'var(--tg-text)' }}>
              {pkg.description}
            </p>
          </div>
        )}

        <div data-lab="" className="card divide-y air-split" style={{ '--tw-divide-opacity': 1 }}>
          {[
            { label: t('pkg_track'),  value: pkg.track_number },
            { label: t('pkg_status'), value: statusDisplay },
            { label: t('pkg_box'),    value: pkg.box_code || null },
            { label: t('pkg_pvz'),    value: pkg.pvz_name },
            { label: t('pkg_added'),  value: pkg.created_at ? new Date(pkg.created_at).toLocaleDateString(dateLocale) : null },
            { label: t('pkg_updated'),value: pkg.updated_at ? new Date(pkg.updated_at).toLocaleDateString(dateLocale) : null },
          ].filter(r => r.value).map(({ label, value }) => (
            <div key={label} className="air-row flex justify-between items-center px-4 py-3"
                 style={{ borderColor: 'var(--border)' }}>
              <span className="text-sm" style={{ color: 'var(--tg-hint)' }}>{label}</span>
              <span className="text-sm font-medium text-right max-w-[60%]" style={{ color: 'var(--tg-text)' }}>
                {value}
              </span>
            </div>
          ))}
        </div>

        {history && history.length > 0 && (
          <div data-lab="" className="card p-4">
            <div className="flex items-center gap-2 mb-3">
              <Clock size={15} style={{ color: 'var(--brand-blue)' }} />
              <p className="section-title">{t('pkg_status_history')}</p>
            </div>
            <div className="flex flex-col gap-2">
              {history.map((h, i) => {
                const hLabel = h.status ? t(`st_${h.status}`) : h.status_label
                const shown = hLabel === `st_${h.status}` ? (h.status_label || h.status) : hLabel
                return (
                <div key={i} className="flex items-start gap-3">
                  <div className="pkg-dot w-2 h-2 rounded-full mt-1.5 flex-shrink-0"
                       data-status={h.status || ''}
                       style={{ background: h.status_color || 'var(--tg-hint)' }} />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium" style={{ color: 'var(--tg-text)' }}>
                      {shown}
                    </p>
                    {h.date && (
                      <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                        {new Date(h.date).toLocaleString(dateLocale, {
                          day: '2-digit', month: '2-digit', year: 'numeric',
                          hour: '2-digit', minute: '2-digit'
                        })}
                      </p>
                    )}
                  </div>
                </div>
              )})}
            </div>
          </div>
        )}

      </LabStagger>

      <Modal
        open={renaming}
        onClose={() => setRenaming(false)}
        title={t('pkg_rename_title')}
        footer={
          <ModalActions
            onCancel={() => setRenaming(false)}
            onConfirm={handleRename}
            loading={saving}
          />
        }
      >
        <input
          type="text"
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder={t('pkg_rename_ph')}
          autoFocus
          className="w-full rounded-xl px-4 py-3.5 text-sm outline-none"
          style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
        />
        {formError && <p className="text-xs mt-2" style={{ color: '#ef4444' }}>{formError}</p>}
      </Modal>

      <Modal
        open={editingTrack}
        onClose={() => setEditingTrack(false)}
        title={t('pkg_edit_track_title')}
        footer={
          <ModalActions
            onCancel={() => setEditingTrack(false)}
            onConfirm={handleEditTrack}
            loading={saving}
          />
        }
      >
        <input
          type="text"
          value={track}
          onChange={(e) => setTrack(e.target.value)}
          placeholder={t('pkg_edit_track_ph')}
          autoFocus
          className="w-full rounded-xl px-4 py-3.5 text-sm outline-none"
          style={{
            background: 'var(--tg-secondary-bg)',
            border: '1px solid var(--border)',
            color: 'var(--tg-text)',
            fontFamily: 'monospace',
          }}
        />
        {formError && <p className="text-xs mt-2" style={{ color: '#ef4444' }}>{formError}</p>}
      </Modal>

      <Modal
        open={deleting}
        onClose={() => setDeleting(false)}
        title={t('pkg_delete_title')}
        footer={
          <ModalActions
            onCancel={() => setDeleting(false)}
            onConfirm={handleDelete}
            confirmLabel={t('pkg_delete_confirm')}
            loading={saving}
            danger
          />
        }
      >
        <p className="text-sm leading-relaxed" style={{ color: 'var(--tg-text)' }}>
          {t('pkg_delete_hint')}
        </p>
        <p className="text-sm font-mono mt-3 break-all" style={{ color: 'var(--tg-hint)' }}>
          {pkg.track_number}
        </p>
        {formError && <p className="text-xs mt-2" style={{ color: '#ef4444' }}>{formError}</p>}
      </Modal>
    </div>
  )
}
