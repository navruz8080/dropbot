import { useState, useEffect, useLayoutEffect, useCallback, useMemo, useRef } from 'react'
import { createPortal } from 'react-dom'
import {
  Wrench,
  Shield,
  Package,
  Search,
  Settings2,
  Sparkles,
  Clock,
  Camera,
  Info,
  CheckCircle,
  BadgePercent,
  ChevronDown,
} from 'lucide-react'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import PageHeader from '../components/PageHeader'
import Modal, { ModalActions } from '../components/Modal'
import { useToast } from '../components/ToastProvider'
import api from '../lib/api'
import { useT } from '../i18n/LanguageContext'
import { useTheme } from '../components/ThemeProvider'
import { AIR_BEADS } from '../lib/airTones'
import { isAirTheme } from '../lib/theme'
import LabStagger from '../motion/LabStagger'

const SERVICE_ICONS = {
  insurance: Shield,
  repack: Package,
  inspection_match: Search,
  inspection_work: Settings2,
}

function ServiceIcon({ serviceKey, size = 20, color = 'var(--brand-blue)' }) {
  const Cmp = SERVICE_ICONS[serviceKey] || Wrench
  return <Cmp size={size} color={color} />
}

const LEVEL_KEY = {
  starter: 'svc_lvl_starter',
  bronze: 'svc_lvl_bronze',
  silver: 'svc_lvl_silver',
  gold: 'svc_lvl_gold',
}

export default function Services() {
  const { t, dateLocale } = useT()
  const { theme } = useTheme()
  const levelName = (id) => (LEVEL_KEY[id] ? t(LEVEL_KEY[id]) : (id || ''))
  const { toast } = useToast()
  const { data: catalog, loading: lc, error: catalogErr, reload: reloadCatalog } = useApi('services/catalog')
  const { data: ctx, loading: lx } = useApi('services/context')
  const { data: myRequests, loading: lr, reload } = useApi('services/my-requests')
  const {
    data: eligibleTracks,
    loading: ltTracks,
    error: eligibleTracksErr,
    reload: reloadEligibleTracks,
  } = useApi('services/eligible-tracks')

  const reloadAll = useCallback(() => {
    reloadCatalog()
    reload()
    reloadEligibleTracks()
  }, [reloadCatalog, reload, reloadEligibleTracks])

  const [selected, setSelected] = useState(null)
  const [track, setTrack] = useState('')
  const [trackListOpen, setTrackListOpen] = useState(false)
  const [trackListPos, setTrackListPos] = useState(null)
  const trackFieldWrapRef = useRef(null)
  const trackDropdownPanelRef = useRef(null)
  const [declaredValue, setDeclaredValue] = useState('')
  const [comment, setComment] = useState('')
  const [preview, setPreview] = useState(null)
  const [previewErr, setPreviewErr] = useState(null)
  const [saving, setSaving] = useState(false)

  const openModal = (item) => {
    setSelected(item)
    setTrack('')
    setTrackListOpen(false)
    setDeclaredValue('')
    setComment('')
    setPreview(null)
    setPreviewErr(null)
    reloadEligibleTracks()
  }

  const closeModal = () => {
    setSelected(null)
    setTrackListOpen(false)
    setPreview(null)
    setPreviewErr(null)
  }

  // Оценка стоимости (как в боте)
  useEffect(() => {
    if (!selected) return
    const h = setTimeout(async () => {
      try {
        setPreviewErr(null)
        if (selected.requires_declared_value) {
          const v = parseFloat(String(declaredValue).replace(',', '.'))
          if (!v || v <= 0) {
            setPreview(null)
            return
          }
        }
        const body = {
          service_key: selected.service_key,
          declared_value: selected.requires_declared_value
            ? parseFloat(String(declaredValue).replace(',', '.'))
            : undefined,
        }
        const p = await api.post('services/preview', body)
        setPreview(p)
      } catch (e) {
        setPreview(null)
        setPreviewErr(e.message || '')
      }
    }, 450)
    return () => clearTimeout(h)
  }, [selected, declaredValue])

  const canSubmit = useMemo(() => {
    if (!selected || !track.trim() || track.trim().length < 3) return false
    if (selected.requires_declared_value) {
      const v = parseFloat(String(declaredValue).replace(',', '.'))
      if (!v || v <= 0) return false
    }
    return true
  }, [selected, track, declaredValue])

  const handleSubmit = useCallback(async () => {
    if (!selected || !canSubmit) return
    setSaving(true)
    try {
      const dv = selected.requires_declared_value
        ? parseFloat(String(declaredValue).replace(',', '.'))
        : undefined
      const res = await api.post('services/request', {
        service_key: selected.service_key,
        track_number: track.trim(),
        comment: comment.trim() || undefined,
        declared_value: dv,
      })
      closeModal()
      reloadAll()
      const sum = res?.final_price != null ? t('svc_sum', { n: Number(res.final_price).toFixed(2) }) : ''
      toast(t('svc_ok', { id: res.request_id, sum }))
    } catch (e) {
      toast(e.message || t('svc_fail'), { type: 'error' })
    } finally {
      setSaving(false)
    }
  }, [selected, canSubmit, track, comment, declaredValue, reloadAll, t, toast])

  useLayoutEffect(() => {
    if (!trackListOpen) {
      setTrackListPos(null)
      return
    }
    const measure = () => {
      const el = trackFieldWrapRef.current
      if (!el) return
      const r = el.getBoundingClientRect()
      setTrackListPos({ top: r.bottom + 4, left: r.left, width: r.width })
    }
    measure()
    window.addEventListener('resize', measure)
    window.addEventListener('scroll', measure, true)
    return () => {
      window.removeEventListener('resize', measure)
      window.removeEventListener('scroll', measure, true)
    }
  }, [trackListOpen])

  useEffect(() => {
    if (!trackListOpen) return
    const close = (e) => {
      const t = e.target
      if (trackFieldWrapRef.current?.contains(t) || trackDropdownPanelRef.current?.contains(t)) return
      setTrackListOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('touchstart', close, { passive: true })
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('touchstart', close)
    }
  }, [trackListOpen])

  if (lc || lr || lx) return <Loader full />

  const level = ctx?.loyalty_level || 'starter'
  const levelLabel = levelName(level)
  const discountHint = `${ctx?.loyalty_discount_percent ?? 0}%`
  const eligibleList = Array.isArray(eligibleTracks) ? eligibleTracks : []

  const trackDropdownPanel =
    trackListOpen && trackListPos
      ? createPortal(
          <ul
            ref={trackDropdownPanelRef}
            className="fixed max-h-52 overflow-y-auto rounded-xl border py-1 shadow-lg"
            style={{
              top: trackListPos.top,
              left: trackListPos.left,
              width: Math.max(trackListPos.width, 200),
              zIndex: 200,
              background: 'var(--tg-bg)',
              borderColor: 'var(--border)',
            }}
          >
            {ltTracks && (
              <li className="px-4 py-3 text-xs" style={{ color: 'var(--tg-hint)' }}>
                {t('svc_load_list')}
              </li>
            )}
            {!ltTracks && eligibleTracksErr && (
              <li className="px-4 py-3 text-xs leading-relaxed" style={{ color: '#f97316' }}>
                {eligibleTracksErr}
              </li>
            )}
            {!ltTracks && !eligibleTracksErr && eligibleList.length === 0 && (
              <li className="px-4 py-3 text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
                {t('svc_no_tracks')}
              </li>
            )}
            {!ltTracks &&
              !eligibleTracksErr &&
              eligibleList.map((t) => (
                <li key={t.id} style={{ borderBottom: '1px solid var(--border)' }} className="last:border-b-0">
                  <button
                    type="button"
                    className="w-full text-left px-4 py-2.5 active:opacity-80"
                    style={{ background: 'transparent' }}
                    onClick={() => {
                      setTrack((t.track_number || '').trim())
                      setTrackListOpen(false)
                    }}
                  >
                    <p className="text-sm font-mono break-all" style={{ color: 'var(--tg-text)' }}>
                      {t.track_number}
                    </p>
                    <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                      {t.status_label}
                    </p>
                  </button>
                </li>
              ))}
          </ul>,
          document.body
        )
      : null

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('svc_title')} subtitle={t('svc_sub')} />

      <div className="px-4 flex flex-col gap-4">
        {/* Лояльность */}
        {ctx && (
          <div className="card p-4 flex items-start gap-3">
            <div
              className="air-ico w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
              style={{ background: isAirTheme(theme) ? 'var(--air-accent)' : 'var(--brand-blue)18' }}
            >
              <Sparkles size={20} color={isAirTheme(theme) ? '#16131C' : 'var(--brand-blue)'} />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
                {t('svc_level', { level: levelLabel })}
              </p>
              <p className="text-xs mt-1 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
                {t('svc_discount')}<span className="font-semibold" style={{ color: 'var(--tg-text)' }}>{discountHint}</span>
                {ctx.next_level && ctx.remaining_to_next > 0 && (
                  <>{t('svc_next', { level: levelName(ctx.next_level), n: ctx.remaining_to_next })}</>
                )}
              </p>
            </div>
          </div>
        )}

        {/* Инфо */}
        <div className="card p-4">
          <div className="flex items-center gap-2 mb-2">
            <Info size={16} style={{ color: 'var(--brand-blue)' }} />
            <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
              {t('svc_how')}
            </p>
          </div>
          <ul className="text-sm space-y-2 leading-relaxed" style={{ color: 'var(--tg-text)' }}>
            <li>{t('svc_h1')}</li>
            <li>{t('svc_h2')}</li>
            <li>{t('svc_h3')}</li>
          </ul>
          <div className="flex flex-wrap gap-3 mt-3 pt-3 border-t" style={{ borderColor: 'var(--border)' }}>
            <span className="inline-flex items-center gap-1 text-xs" style={{ color: 'var(--tg-hint)' }}>
              <Clock size={14} /> 24–48 ч
            </span>
            <span className="inline-flex items-center gap-1 text-xs" style={{ color: 'var(--tg-hint)' }}>
              <Camera size={14} /> {t('svc_report')}
            </span>
            <span className="inline-flex items-center gap-1 text-xs" style={{ color: 'var(--tg-hint)' }}>
              <BadgePercent size={14} /> {t('svc_discounts')}
            </span>
          </div>
        </div>

        {catalogErr && (
          <div
            className="rounded-2xl p-4 flex flex-col gap-2"
            style={{ background: 'rgba(239,68,68,0.12)', border: '1px solid rgba(239,68,68,0.35)' }}
          >
            <p className="text-sm font-medium" style={{ color: 'var(--tg-text)' }}>
              {t('svc_catalog_fail')}
            </p>
            <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{catalogErr}</p>
            <button
              type="button"
              onClick={() => reloadCatalog()}
              className="py-2.5 rounded-xl text-sm font-semibold"
              style={{ background: 'var(--tg-secondary-bg)', color: 'var(--brand-blue)' }}
            >
              {t('svc_retry')}
            </button>
          </div>
        )}

        {/* Каталог */}
        {catalog?.length > 0 && (
          <div>
            <p className="section-title mb-2">{t('svc_choose')}</p>
            <LabStagger className="flex flex-col gap-2" step={42}>
              {catalog.map((s, index) => (
                <button
                  key={s.id}
                  type="button"
                  data-lab=""
                  onClick={() => openModal(s)}
                  className="card p-4 text-left flex items-start gap-3 active:opacity-75 transition-opacity"
                >
                  <div
                    className="air-ico w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
                    style={{ background: isAirTheme(theme) ? AIR_BEADS[index % AIR_BEADS.length] : 'var(--brand-blue)18' }}
                  >
                    <ServiceIcon serviceKey={s.service_key} color={isAirTheme(theme) ? '#16131C' : 'var(--brand-blue)'} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="font-medium text-sm" style={{ color: 'var(--tg-text)' }}>
                      {s.name}
                    </p>
                    {s.description && (
                      <p className="text-xs mt-1 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
                        {s.description}
                      </p>
                    )}
                    <p className="text-xs mt-1.5" style={{ color: 'var(--tg-text)' }}>
                      {s.pricing_note}
                    </p>
                  </div>
                </button>
              ))}
            </LabStagger>
          </div>
        )}

        {/* Мои заявки */}
        {myRequests?.length > 0 && (
          <div>
            <p className="section-title mb-2">{t('svc_mine')}</p>
            <LabStagger className="card overflow-hidden air-split" step={40}>
              {myRequests.map((r, i) => (
                <div
                  key={r.id ?? i}
                  data-lab=""
                  className={`air-row px-4 py-3.5 ${i < myRequests.length - 1 ? 'border-b' : ''}`}
                  style={{ borderColor: 'var(--border)' }}
                >
                  <div className="flex items-start gap-3">
                    <CheckCircle size={18} color="#10b981" className="flex-shrink-0 mt-0.5" />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium" style={{ color: 'var(--tg-text)' }}>
                        {r.service_name}
                      </p>
                      <p className="text-xs mt-0.5 font-mono" style={{ color: 'var(--tg-hint)' }}>
                        {r.track_number}
                      </p>
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 mt-1.5 text-xs" style={{ color: 'var(--tg-hint)' }}>
                        <span
                          className="px-2 py-0.5 rounded-md text-[11px] font-medium"
                          style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                        >
                          {r.status_label || r.status}
                        </span>
                        {r.final_price != null && r.final_price > 0 && (
                          <span>{Number(r.final_price).toFixed(2)} {t('svc_somoni')}</span>
                        )}
                        {r.created_at && (
                          <span>{new Date(r.created_at).toLocaleString(dateLocale, { dateStyle: 'short', timeStyle: 'short' })}</span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </LabStagger>
          </div>
        )}

        {!catalogErr && Array.isArray(catalog) && catalog.length === 0 && !myRequests?.length && (
          <div className="text-center py-16">
            <Wrench size={40} className="mx-auto mb-3" style={{ color: 'var(--tg-hint)' }} />
            <p style={{ color: 'var(--tg-hint)' }}>{t('svc_empty')}</p>
          </div>
        )}
      </div>

      <Modal
        open={!!selected}
        onClose={closeModal}
        title={selected ? selected.name : ''}
        footer={
          selected ? (
            <ModalActions
              onCancel={closeModal}
              onConfirm={handleSubmit}
              confirmLabel={t('svc_send')}
              loading={saving}
              disabled={!canSubmit}
            />
          ) : null
        }
      >
        {selected && (
          <>
            <p className="text-xs leading-relaxed mb-3" style={{ color: 'var(--tg-hint)' }}>
              {selected.description}
            </p>
            <p className="text-sm mb-4" style={{ color: 'var(--tg-text)' }}>
              {selected.pricing_note}
            </p>

            <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--tg-hint)' }}>
              {t('svc_pkg')}
            </label>
            <p className="text-[11px] mb-2 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
              {t('svc_pkg_hint')}
            </p>

            <div className="relative mb-2" ref={trackFieldWrapRef}>
              <div
                className="flex rounded-xl overflow-hidden border"
                style={{ borderColor: 'var(--border)', background: 'var(--tg-secondary-bg)' }}
              >
                <input
                  type="text"
                  autoCapitalize="characters"
                  autoCorrect="off"
                  placeholder={t('svc_track_ph')}
                  value={track}
                  onChange={(e) => setTrack(e.target.value)}
                  className="flex-1 min-w-0 px-4 py-3 text-sm outline-none border-0 bg-transparent"
                  style={{ color: 'var(--tg-text)' }}
                />
                <button
                  type="button"
                  aria-label={t('svc_tracks')}
                  className="flex-shrink-0 px-3 flex items-center justify-center active:opacity-70"
                  style={{
                    borderLeft: '1px solid var(--border)',
                    background: 'var(--tg-secondary-bg)',
                  }}
                  onClick={(e) => {
                    e.preventDefault()
                    e.stopPropagation()
                    setTrackListOpen((v) => !v)
                  }}
                >
                  <ChevronDown
                    size={20}
                    color="var(--tg-hint)"
                    className={`transition-transform duration-200 ${trackListOpen ? 'rotate-180' : ''}`}
                  />
                </button>
              </div>
              {trackDropdownPanel}
            </div>

            <p className="text-[11px] mb-4 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
              {t('svc_list_hint')}
            </p>

            {selected.requires_declared_value && (
              <>
                <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--tg-hint)' }}>
                  {t('svc_declared')}
                </label>
                <input
                  type="text"
                  inputMode="decimal"
                  placeholder={t('svc_value_ph')}
                  value={declaredValue}
                  onChange={(e) => setDeclaredValue(e.target.value)}
                  className="w-full rounded-xl px-4 py-3 text-sm outline-none mb-4"
                  style={{
                    background: 'var(--tg-secondary-bg)',
                    border: '1px solid var(--border)',
                    color: 'var(--tg-text)',
                  }}
                />
              </>
            )}

            <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--tg-hint)' }}>
              {t('svc_comment')}
            </label>
            <p className="text-[11px] mb-2 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
              {t('svc_comment_hint')}
            </p>
            <textarea
              rows={3}
              placeholder={t('svc_comment_ph')}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              className="w-full rounded-xl px-4 py-3 text-sm outline-none resize-none mb-4"
              style={{
                background: 'var(--tg-secondary-bg)',
                border: '1px solid var(--border)',
                color: 'var(--tg-text)',
              }}
            />

            {/* Превью цены */}
            {preview && (
              <div
                className="rounded-xl p-3 mb-2"
                style={{ background: 'var(--brand-blue)' + '12', border: '1px solid var(--border)' }}
              >
                <p className="text-xs font-medium mb-2" style={{ color: 'var(--tg-text)' }}>
                  {t('svc_calc')}
                </p>
                <div className="text-xs space-y-1" style={{ color: 'var(--tg-hint)' }}>
                  <div className="flex justify-between gap-2">
                    <span>{t('svc_base')}</span>
                    <span>{Number(preview.base_price).toFixed(2)} {t('svc_somoni')}</span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span>{t('svc_disc_lbl')}</span>
                    <span>{Number(preview.discount_percent).toFixed(0)}%</span>
                  </div>
                  <div
                    className="flex justify-between gap-2 pt-2 mt-1 border-t font-semibold text-sm"
                    style={{ borderColor: 'var(--border)', color: 'var(--tg-text)' }}
                  >
                    <span>{t('svc_pay')}</span>
                    <span>{Number(preview.final_price).toFixed(2)} {t('svc_somoni')}</span>
                  </div>
                </div>
              </div>
            )}
            {previewErr && selected.requires_declared_value && declaredValue && (
              <p className="text-xs mb-2" style={{ color: '#f97316' }}>
                {previewErr}
              </p>
            )}
          </>
        )}
      </Modal>
    </div>
  )
}
