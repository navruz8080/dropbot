import { useEffect, useMemo, useRef, useState } from 'react'
import { Navigate } from 'react-router-dom'
import { Check, Keyboard, MapPin, ScanLine, X } from 'lucide-react'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import useAdminPvz from '../hooks/useAdminPvz'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import PvzBar from '../components/PvzBar'
import Loader from '../components/Loader'
import { useT } from '../i18n/LanguageContext'
import { formatBoxPkgRange } from '../lib/boxPkgRange'
import { normalizeTrack, peelIncoming, takeScans } from '../lib/trackFormat'
import { focusForScanner, keepScannerFocus, lockScannerFocus } from '../lib/scannerFocus'

export default function AdminPvzSort() {
  const { t, dateLocale } = useT()
  const { pvzId, pvz, loading: pvzLoading } = useAdminPvz()
  const { data: boxes, reload: reloadBoxes } = useApi(pvzId ? `admin/pvz/${pvzId}/in-stock` : null)
  const { data: shelves, reload: reloadShelves } = useApi(pvzId ? `admin/pvz/${pvzId}/shelves` : null)
  const inputRef = useRef(null)
  const [mode, setMode] = useState('pick')
  const [box, setBox] = useState(null)
  const [nobox, setNobox] = useState(false)
  const [track, setTrack] = useState('')
  const [scanned, setScanned] = useState([])
  const [looking, setLooking] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [flash, setFlash] = useState('')
  const [showKb, setShowKb] = useState(false)
  const lastLooked = useRef('')
  const lookingTrack = useRef('')
  const lookupRef = useRef(null)
  const showKbRef = useRef(false)
  const modeRef = useRef(mode)
  showKbRef.current = showKb
  modeRef.current = mode

  const holdFocus = () => {
    if (modeRef.current !== 'scan' || showKbRef.current) return
    lockScannerFocus(inputRef.current)
  }

  useEffect(() => {
    if (pvzId && mode === 'scan' && !showKb) {
      setTimeout(() => focusForScanner(inputRef.current), 200)
    }
  }, [pvzId, mode, showKb])

  useEffect(() => {
    if (mode !== 'scan' || showKb) return undefined
    const onVis = () => {
      if (document.visibilityState === 'visible') holdFocus()
    }
    document.addEventListener('visibilitychange', onVis)
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [mode, showKb])

  useEffect(() => {
    if (mode !== 'scan' || showKb) return undefined
    const onKey = (e) => {
      const el = inputRef.current
      if (!el || document.activeElement === el) return
      const tag = document.activeElement?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
      if (e.ctrlKey || e.metaKey || e.altKey) return
      if (e.key === 'Enter') {
        e.preventDefault()
        submitRef.current?.(el.value)
        return
      }
      if (e.key.length !== 1) return
      e.preventDefault()
      const next = normalizeTrack(`${el.value || ''}${e.key}`)
      setTrack(next)
      lastLooked.current = ''
      keepScannerFocus(el)
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [mode, showKb])

  const startBox = (b) => {
    setBox(b)
    setNobox(false)
    setScanned([])
    setTrack('')
    setError('')
    setFlash('')
    lastLooked.current = ''
    setMode('scan')
  }

  const startNobox = () => {
    setBox(null)
    setNobox(true)
    setScanned([])
    setTrack('')
    setError('')
    setFlash('')
    lastLooked.current = ''
    setMode('scan')
  }

  const resetPick = () => {
    setMode('pick')
    setBox(null)
    setNobox(false)
    setScanned([])
    setTrack('')
    lastLooked.current = ''
  }

  const submitScan = async (raw) => {
    const { ready, rest } = takeScans(raw)
    setTrack(rest)
    for (const code of ready) {
      await lookup(code)
    }
  }
  const submitRef = useRef(null)
  submitRef.current = submitScan

  const lookup = async (raw) => {
    const value = normalizeTrack(raw)
    if (value.length < 3 || lookingTrack.current === value || lastLooked.current === value) return
    lookingTrack.current = value
    setLooking(true)
    setError('')
    setFlash('')
    try {
      if (scanned.some((p) => normalizeTrack(p.track_number) === value)) {
        setFlash(t('adm_pvz_sort_dup'))
        lastLooked.current = value
        return
      }
      const res = await api.get(`admin/pvz/${pvzId}/sort/scan`, {
        params: { track: value, box_id: box?.id || undefined },
      })
      const pkg = res.package
      if (!pkg?.id) throw new Error(t('adm_err_lookup'))
      if (scanned.some((p) => p.id === pkg.id)) {
        setFlash(t('adm_pvz_sort_dup'))
      } else {
        setScanned((prev) => [pkg, ...prev])
      }
      lastLooked.current = value
    } catch (e) {
      lastLooked.current = ''
      setError(e.message || t('adm_err_lookup'))
    } finally {
      lookingTrack.current = ''
      setLooking(false)
      holdFocus()
    }
  }
  lookupRef.current = lookup

  useEffect(() => {
    if (mode !== 'scan') return undefined
    const { ready, rest } = takeScans(track)
    if (!ready.length) return undefined
    const delay = ready.length > 1 || rest ? 0 : 280
    const timer = setTimeout(() => {
      setTrack(rest)
      ready.forEach((code) => lookupRef.current?.(code))
    }, delay)
    return () => clearTimeout(timer)
  }, [track, mode])

  const place = async (shelfId) => {
    if (!scanned.length || !shelfId) return
    setSaving(true)
    setError('')
    try {
      const res = await api.post(`admin/pvz/${pvzId}/sort/place`, {
        shelf_id: shelfId,
        package_ids: scanned.map((p) => p.id),
      })
      setFlash(res.message || t('adm_pvz_sort_placed', { n: scanned.length, shelf: '' }))
      resetPick()
      await reloadBoxes()
      await reloadShelves()
    } catch (e) {
      setError(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  const groups = useMemo(() => {
    const map = new Map()
    for (const p of scanned) {
      const key = p.user_id ?? `none-${p.id}`
      let g = map.get(key)
      if (!g) {
        const c = p.client || {}
        g = {
          key,
          user_code: p.user_code,
          full_name: p.full_name,
          count: 0,
          need: 0,
          other: 0,
          shelves: c.shelves || [],
        }
        map.set(key, g)
      }
      g.count += 1
      const c = p.client
      if (c) {
        const need = box?.id ? c.box_left : c.pvz_left
        g.need = Math.max(g.need, need || 0)
        g.other = Math.max(g.other, Math.max(0, (c.pvz_left || 0) - (c.box_left || 0)))
        g.shelves = c.shelves || g.shelves
      }
    }
    return Array.from(map.values()).map((g) => ({ ...g, need: Math.max(g.need, g.count) }))
  }, [scanned, box])

  const lastGroup = useMemo(() => {
    const p = scanned[0]
    if (!p) return null
    return groups.find((g) => g.key === (p.user_id ?? `none-${p.id}`)) || null
  }, [scanned, groups])

  const hintShelves = useMemo(() => {
    const map = new Map()
    for (const g of groups) {
      for (const sh of g.shelves) {
        const list = map.get(sh.id) || []
        list.push({ code: g.user_code, count: sh.count })
        map.set(sh.id, list)
      }
    }
    return map
  }, [groups])

  if (pvzLoading) return <Loader full />
  if (!pvzId) return <Navigate to="/admin/pvz" replace />

  const boxList = boxes || []
  const shelfList = shelves || []

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_pvz_sort')} subtitle={t('adm_pvz_sort_sub')} back="/admin/pvz" />
        <PvzBar pvz={pvz} />
        <div className="px-4 flex flex-col gap-3">
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>{flash}</div>
          )}
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error}</div>
          )}

          {mode === 'pick' && (
            <>
              <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_sort_nobox_hint')}</p>
              <button
                type="button"
                onClick={startNobox}
                className="rounded-xl px-4 py-3.5 flex items-center gap-3"
                style={{ background: 'var(--brand-blue)', color: '#fff' }}
              >
                <ScanLine size={18} />
                <span className="text-sm font-semibold">{t('adm_pvz_sort_nobox')}</span>
              </button>
              <p className="section-title mt-1">{t('adm_pvz_sort_pick')}</p>
              {!boxList.length && (
                <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_sort_empty')}</p>
              )}
              {boxList.map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => startBox(b)}
                  className="text-left rounded-xl px-3 py-3"
                  style={{ background: 'var(--tg-secondary-bg)' }}
                >
                  <p className="font-mono text-sm font-bold" style={{ color: 'var(--tg-text)' }}>{b.box_code}</p>
                  <p className="text-[11px] mt-1" style={{ color: 'var(--tg-hint)' }}>
                    {t('adm_pvz_sort_left', { n: b.packages_count || 0, total: b.total_count || 0 })}
                    {formatBoxPkgRange(b.packages_from, b.packages_to, dateLocale)
                      ? ` · ${formatBoxPkgRange(b.packages_from, b.packages_to, dateLocale)}`
                      : ''}
                  </p>
                </button>
              ))}
            </>
          )}

          {mode === 'scan' && (
            <>
              <p className="text-xs" style={{ color: 'var(--tg-hint)' }}>
                {nobox
                  ? t('adm_pvz_sort_scan_all')
                  : t('adm_pvz_sort_scan_box', { code: box?.box_code || '' })}
              </p>
              <div className="flex gap-2">
                <input
                  ref={inputRef}
                  type="text"
                  value={track}
                  placeholder={t('adm_track_ph')}
                  data-scanner-field=""
                  inputMode={showKb ? 'text' : 'none'}
                  autoCapitalize="characters"
                  autoComplete="off"
                  autoCorrect="off"
                  spellCheck={false}
                  enterKeyHint="done"
                  onBlur={() => {
                    setTimeout(() => {
                      if (modeRef.current !== 'scan' || showKbRef.current) return
                      keepScannerFocus(inputRef.current)
                    }, 80)
                  }}
                  onChange={(e) => {
                    const next = normalizeTrack(e.target.value)
                    const peeled = peelIncoming(track, next)
                    if (peeled !== next && normalizeTrack(track).length >= 12) {
                      lookup(normalizeTrack(track))
                    }
                    setTrack(peeled)
                    lastLooked.current = ''
                    setError('')
                  }}
                  onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); submitScan(e.currentTarget.value) } }}
                  className="flex-1 rounded-xl px-4 py-3.5 text-sm outline-none font-mono"
                  style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
                />
                <button
                  type="button"
                  tabIndex={-1}
                  title={t('adm_kb_toggle')}
                  onClick={() => {
                    setShowKb((v) => {
                      const next = !v
                      setTimeout(() => {
                        const el = inputRef.current
                        if (!el) return
                        if (next) el.focus()
                        else focusForScanner(el)
                      }, 0)
                      return next
                    })
                  }}
                  className="w-12 rounded-xl flex items-center justify-center"
                  style={{ background: showKb ? 'var(--brand-blue)' : 'var(--tg-secondary-bg)', color: showKb ? '#fff' : 'var(--tg-hint)' }}
                >
                  <Keyboard size={18} />
                </button>
                <button
                  type="button"
                  tabIndex={-1}
                  onClick={() => lookup()}
                  disabled={looking || track.trim().length < 3}
                  className="w-12 rounded-xl flex items-center justify-center disabled:opacity-40"
                  style={{ background: 'var(--brand-blue)' }}
                >
                  {looking
                    ? <span className="w-5 h-5 rounded-full border-2 border-white/40 border-t-white animate-spin" />
                    : <ScanLine size={20} color="#fff" />}
                </button>
              </div>

              {lastGroup && lastGroup.need > 0 && (
                <ClientCard group={lastGroup} t={t} />
              )}

              <p className="section-title">{t('adm_pvz_sort_scanned', { n: scanned.length })}</p>
              {!scanned.length && (
                <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_sort_none')}</p>
              )}
              {scanned.map((p) => (
                <div
                  key={p.id}
                  className="rounded-xl px-3 py-2.5 flex items-center gap-2"
                  style={{ background: 'var(--tg-secondary-bg)' }}
                >
                  <div className="flex-1 min-w-0">
                    <p className="font-mono text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>{p.track_number}</p>
                    <p className="text-[11px] truncate" style={{ color: 'var(--tg-hint)' }}>
                      {p.user_code ? `${p.user_code} · ` : ''}{p.full_name || p.user_id || '—'}
                      {p.box_code ? ` · ${p.box_code}` : ''}
                    </p>
                  </div>
                  {p.client && (box?.id ? p.client.box_left : p.client.pvz_left) > 1 && (
                    <span
                      className="text-[11px] font-semibold px-2 py-1 rounded-lg flex-shrink-0"
                      style={{ background: 'var(--tg-bg)', color: 'var(--tg-hint)' }}
                    >
                      {box?.id ? p.client.box_left : p.client.pvz_left} {t('adm_pvz_sort_pcs')}
                    </span>
                  )}
                  <button
                    type="button"
                    tabIndex={-1}
                    onMouseDown={(e) => e.preventDefault()}
                    onClick={() => setScanned((prev) => prev.filter((x) => x.id !== p.id))}
                    className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
                    style={{ background: 'var(--tg-bg)', color: 'var(--tg-hint)' }}
                  >
                    <X size={14} />
                  </button>
                </div>
              ))}

              <button
                type="button"
                tabIndex={-1}
                disabled={!scanned.length}
                onClick={() => { setError(''); setMode('shelf') }}
                className="py-3.5 rounded-xl text-sm font-semibold text-white disabled:opacity-50"
                style={{ background: 'var(--brand-blue)' }}
              >
                {t('adm_pvz_sort_done')}
              </button>
              <button type="button" onClick={resetPick} className="text-xs py-1" style={{ color: 'var(--brand-blue)' }}>
                {t('cancel')}
              </button>
            </>
          )}

          {mode === 'shelf' && (
            <>
              <p className="text-sm" style={{ color: 'var(--tg-text)' }}>
                {t('adm_pvz_sort_place', { n: scanned.length })}
              </p>
              <p className="section-title">{t('adm_pvz_sort_in_pile')}</p>
              <div className="flex flex-col gap-1.5">
                {groups.map((g) => (
                  <div
                    key={g.key}
                    className="rounded-xl px-3 py-2.5 flex items-center gap-2"
                    style={{ background: 'var(--tg-secondary-bg)' }}
                  >
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
                        {g.user_code ? `${g.user_code} · ` : ''}{g.full_name || '—'}
                      </p>
                      {g.shelves.length > 0 && (
                        <p className="text-[11px] truncate" style={{ color: 'var(--tg-hint)' }}>
                          {t('adm_pvz_sort_already_on')}: {g.shelves.map((sh) => `${sh.name} (${sh.count})`).join(', ')}
                        </p>
                      )}
                    </div>
                    <span className="text-sm font-bold flex-shrink-0" style={{ color: 'var(--tg-text)' }}>
                      {g.count}{g.need > g.count ? ` / ${g.need}` : ''}
                    </span>
                  </div>
                ))}
              </div>
              <p className="section-title">{t('adm_pvz_shelf')}</p>
              <div className="grid grid-cols-5 gap-1.5">
                {shelfList.map((s) => {
                  const mine = hintShelves.get(s.id)
                  return (
                    <button
                      key={s.id}
                      type="button"
                      disabled={saving}
                      onClick={() => place(s.id)}
                      className="py-2 rounded-lg text-xs font-semibold disabled:opacity-50 relative"
                      style={{
                        background: 'var(--tg-secondary-bg)',
                        color: 'var(--tg-text)',
                        boxShadow: mine ? 'inset 0 0 0 2px var(--brand-blue)' : undefined,
                      }}
                    >
                      {s.name}
                      {s.packages_count ? <span className="opacity-60"> {s.packages_count}</span> : null}
                    </button>
                  )
                })}
              </div>
              <button
                type="button"
                disabled={saving}
                onClick={() => { setMode('scan'); setTimeout(() => focusForScanner(inputRef.current), 200) }}
                className="text-xs py-1"
                style={{ color: 'var(--brand-blue)' }}
              >
                {t('adm_pvz_sort_back_scan')}
              </button>
            </>
          )}
        </div>
      </div>
    </AdminGate>
  )
}

function ClientCard({ group, t }) {
  const done = group.count >= group.need
  return (
    <div
      className="rounded-2xl p-4 flex items-center gap-4"
      style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
    >
      <div
        className="w-16 h-16 rounded-2xl flex flex-col items-center justify-center flex-shrink-0"
        style={{ background: 'var(--tg-bg)' }}
      >
        <span className="text-2xl font-bold leading-none" style={{ color: 'var(--tg-text)' }}>{group.need}</span>
        <span className="text-[10px] mt-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_pvz_sort_pcs')}</span>
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
          {group.user_code ? `${group.user_code} · ` : ''}{group.full_name || '—'}
        </p>
        <p className="text-xs mt-0.5 flex items-center gap-1" style={{ color: 'var(--tg-hint)' }}>
          {done && <Check size={12} />}
          {done ? t('adm_pvz_sort_all_scanned') : t('adm_pvz_sort_progress', { k: group.count, n: group.need })}
        </p>
        {group.other > 0 && (
          <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>
            {t('adm_pvz_sort_other_boxes', { n: group.other })}
          </p>
        )}
        {group.shelves.length > 0 && (
          <p className="text-[11px] mt-0.5 flex items-center gap-1" style={{ color: 'var(--brand-blue)' }}>
            <MapPin size={11} />
            {t('adm_pvz_sort_already_on')}: {group.shelves.map((sh) => `${sh.name} (${sh.count})`).join(', ')}
          </p>
        )}
      </div>
    </div>
  )
}
