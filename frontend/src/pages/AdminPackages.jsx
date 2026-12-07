import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowLeft, Search, ScanLine, AlertTriangle, Keyboard,
} from 'lucide-react'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useT } from '../i18n/LanguageContext'
import { normalizeTrack, peelIncoming, suggestLatinTrack, takeScans } from '../lib/trackFormat'

function hideTelegramKeyboard() {
  try { window.Telegram?.WebApp?.hideKeyboard?.() } catch (_) {}
}

/** Фокус для HID-сканера без виртуальной клавиатуры. */
function focusForScanner(el) {
  if (!el || !el.isConnected) return
  el.inputMode = 'none'
  el.readOnly = true
  el.focus({ preventScroll: true })
  requestAnimationFrame(() => {
    if (!el.isConnected) return
    el.readOnly = false
  })
}

export default function AdminPackages() {
  const navigate = useNavigate()
  const { t } = useT()
  const { data: profile, loading: loadingProfile } = useApi('user/profile')
  const { data: meta } = useApi(profile?.is_admin ? 'admin/whoami' : null)
  const { data: frequent, reload: reloadFrequent } = useApi(profile?.is_admin ? 'admin/users/frequent' : null)

  const inputRef = useRef(null)
  const userSearchRef = useRef(null)
  const [track, setTrack] = useState('')
  const [lookup, setLookup] = useState(null)
  const [looking, setLooking] = useState(false)
  const [category, setCategory] = useState('')
  const [userQuery, setUserQuery] = useState('')
  const [users, setUsers] = useState([])
  const [searching, setSearching] = useState(false)
  const searchSeq = useRef(0)
  const [selected, setSelected] = useState(null)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [flash, setFlash] = useState(null)
  const [batch, setBatch] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem('drop_iu_batch') || '[]') } catch { return [] }
  })
  const [finishing, setFinishing] = useState(false)
  const [showKb, setShowKb] = useState(false)
  const [layoutFix, setLayoutFix] = useState(null)
  const lookingTrack = useRef('')
  const lastLooked = useRef('')
  const lookupTrackRef = useRef(null)
  const confirmOpenRef = useRef(false)
  const showKbRef = useRef(false)

  useEffect(() => {
    if (!loadingProfile && profile && !profile.is_admin) navigate('/', { replace: true })
  }, [loadingProfile, profile, navigate])

  useEffect(() => {
    confirmOpenRef.current = confirmOpen
  }, [confirmOpen])

  const armScanner = () => {
    if (confirmOpenRef.current || showKbRef.current) return
    const next = document.activeElement
    if (
      next
      && next !== inputRef.current
      && next !== document.body
      && next !== document.documentElement
      && (next.tagName === 'INPUT' || next.tagName === 'TEXTAREA' || next.tagName === 'SELECT' || next.isContentEditable)
    ) return
    focusForScanner(inputRef.current)
  }

  useEffect(() => {
    if (profile?.is_admin) setTimeout(() => focusForScanner(inputRef.current), 200)
  }, [profile?.is_admin])

  const resetAfterSave = () => {
    setTrack('')
    setLookup(null)
    setUserQuery('')
    setUsers([])
    setSelected(null)
    setConfirmOpen(false)
    setError('')
    lastLooked.current = ''
    lookingTrack.current = ''
    setShowKb(false)
    showKbRef.current = false
    setLayoutFix(null)
    confirmOpenRef.current = false
    setTimeout(armScanner, 0)
    setTimeout(armScanner, 180)
    setTimeout(armScanner, 420)
  }

  const lookupTrack = async (raw) => {
    const suggested = suggestLatinTrack(raw ?? track)
    const value = suggested.track
    if (value.length < 3) {
      setError(t('adm_err_track'))
      return
    }
    if (lookingTrack.current === value) return
    if (lastLooked.current === value) {
      if (!lookup) {
        setTrack('')
        setLayoutFix(null)
        setTimeout(() => focusForScanner(inputRef.current), 40)
      }
      return
    }
    lookingTrack.current = value
    setLooking(true)
    setError('')
    setFlash(null)
    setLookup(null)
    setSelected(null)
    setConfirmOpen(false)
    if (suggested.fixed) setLayoutFix({ from: suggested.from, to: value })
    else setLayoutFix(null)
    try {
      const res = await api.get('admin/packages/lookup', { params: { track: value } })
      lastLooked.current = value
      if (res.action === 'duplicate') {
        setError(t('adm_err_dup', { status: res.status || '—' }))
        setTrack('')
        setLookup(null)
        setTimeout(() => focusForScanner(inputRef.current), 80)
        return
      }
      setTrack(normalizeTrack(res.track_number || value))
      setLookup(res)
      if (res.action === 'promote' && res.owner) {
        confirmOpenRef.current = true
        setSelected(res.owner)
        setConfirmOpen(true)
        inputRef.current?.blur()
        hideTelegramKeyboard()
      } else {
        setTimeout(armScanner, 30)
      }
    } catch (e) {
      lastLooked.current = ''
      setError(e.message || t('adm_err_lookup'))
    } finally {
      lookingTrack.current = ''
      setLooking(false)
    }
  }
  lookupTrackRef.current = lookupTrack

  useEffect(() => {
    const { ready } = takeScans(track)
    const value = ready[ready.length - 1]
    if (!value) return undefined
    if (lookingTrack.current === value) return undefined
    if (lastLooked.current === value) {
      if (!lookup) {
        setTrack('')
        setLayoutFix(null)
        setTimeout(() => focusForScanner(inputRef.current), 40)
      }
      return undefined
    }
    const delay = ready.length > 1 ? 0 : 280
    const timer = setTimeout(() => {
      if (ready.length > 1) setTrack(value)
      lookupTrackRef.current?.(value)
    }, delay)
    return () => clearTimeout(timer)
  }, [track, lookup])

  useEffect(() => {
    const term = userQuery.trim()
    if (!term) {
      searchSeq.current += 1
      setUsers([])
      setSearching(false)
      return
    }
    setSearching(true)
    const seq = ++searchSeq.current
    const timer = setTimeout(async () => {
      try {
        const res = await api.get('admin/users/search', { params: { q: term } })
        if (seq !== searchSeq.current) return
        setUsers(res || [])
      } catch (e) {
        if (seq !== searchSeq.current) return
        setUsers([])
        setError(e.message || t('adm_err_search'))
      } finally {
        if (seq === searchSeq.current) setSearching(false)
      }
    }, 220)
    return () => {
      clearTimeout(timer)
      searchSeq.current += 1
    }
  }, [userQuery, t])

  const save = async () => {
    if (!lookup || lookup.action === 'duplicate') return
    if (!selected?.user_id) { setError(t('adm_err_user')); return }
    setSaving(true)
    setError('')
    try {
      const res = await api.post('admin/packages/intake', {
        track_number: lookup.track_number,
        user_id: selected.user_id,
        category: (lookup.action === 'promote' && lookup.description) ? undefined : (category || undefined),
      })
      const name = res.user?.full_name || selected.full_name || selected.user_id
      if (res.package_id) {
        setBatch((prev) => {
          const next = [...prev.filter((item) => item.id !== res.package_id), {
            id: res.package_id,
            track: res.track_number,
            name,
          }]
          sessionStorage.setItem('drop_iu_batch', JSON.stringify(next))
          return next
        })
      }
      setFlash({
        action: res.action,
        track: res.track_number,
        name,
        code: res.user?.user_code || selected.user_code,
      })
      resetAfterSave()
      reloadFrequent()
    } catch (e) {
      setError(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  const finishScan = async () => {
    if (!batch.length || finishing) return
    setFinishing(true)
    setError('')
    try {
      const res = await api.post('admin/packages/intake/finish', {
        package_ids: batch.map((item) => item.id),
      })
      if (!res?.users) throw new Error(t('adm_err_finish'))
      sessionStorage.removeItem('drop_iu_batch')
      setBatch([])
      setFlash({ action: 'finished', users: res.users || 0, packages: res.packages || 0 })
    } catch (e) {
      setError(e.message || t('adm_err_finish'))
    } finally {
      setFinishing(false)
    }
  }

  const pickUser = (u) => {
    setSelected(u)
    confirmOpenRef.current = true
    setConfirmOpen(true)
    setUserQuery('')
    setUsers([])
    setError('')
    // Клавиатуру прячем после фиксации body в Modal — иначе экран
    // смещается и палец попадает в строку поиска вместо клиента.
    setTimeout(() => {
      document.activeElement?.blur?.()
      hideTelegramKeyboard()
    }, 80)
  }

  const closeConfirm = () => {
    if (saving) return
    confirmOpenRef.current = false
    setConfirmOpen(false)
    setSelected(null)
    setTimeout(armScanner, 60)
    setTimeout(armScanner, 280)
  }

  if (loadingProfile || (profile && !profile.is_admin)) return <Loader full />

  const categories = meta?.categories || []
  const promote = lookup?.action === 'promote'
  const canSave = lookup && lookup.action !== 'duplicate' && selected?.user_id && !saving
  const freq = frequent || []

  return (
    <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <div className="flex items-center gap-3 px-4 pt-4 pb-4">
        <button onClick={() => navigate('/admin')}
          className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center">
          <ArrowLeft size={18} style={{ color: 'var(--tg-text)' }} />
        </button>
        <div className="min-w-0">
          <h1 className="text-xl font-bold" style={{ color: 'var(--tg-text)' }}>{t('adm_title')}</h1>
          <p className="text-xs" style={{ color: 'var(--tg-hint)' }}>{t('adm_sub')}</p>
        </div>
      </div>

      <div className="px-4 flex flex-col gap-3">
        {flash && (
          <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>
            {flash.action === 'finished'
              ? t('adm_scan_sent').replace('{users}', flash.users).replace('{packages}', flash.packages)
              : (
                <>
                  {flash.action === 'promoted' ? t('adm_flash_promoted') : t('adm_flash_created')}
                  {' · '}
                  <span className="font-mono font-semibold">{flash.track}</span>
                  {' → '}
                  {flash.code ? `${flash.code} · ` : ''}
                  {flash.name}
                </>
              )}
          </div>
        )}

        {batch.length > 0 && (
          <button
            type="button"
            onClick={finishScan}
            disabled={finishing}
            className="rounded-2xl py-3.5 text-sm font-bold active:opacity-80"
            style={{ background: '#D6FF4A', color: '#16131C' }}
          >
            {finishing ? t('adm_scan_sending') : t('adm_scan_finish').replace('{n}', batch.length)}
          </button>
        )}

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('adm_track')}</p>
          <div className="flex gap-2">
            <input
              ref={inputRef}
              type="text"
              value={track}
              placeholder={t('adm_track_ph')}
              data-scanner-field=""
              inputMode={showKb ? 'text' : 'none'}
              enterKeyHint="done"
              autoCapitalize="characters"
              autoComplete="off"
              autoCorrect="off"
              spellCheck={false}
              onChange={e => {
                const v = peelIncoming(track, e.target.value)
                setTrack(v)
                setLayoutFix(null)
                if (lastLooked.current && lastLooked.current !== v) lastLooked.current = ''
                setLookup(null)
                setSelected(null)
                confirmOpenRef.current = false
                setConfirmOpen(false)
                setError('')
              }}
              onBlur={() => {
                setTimeout(armScanner, 80)
              }}
              onKeyDown={e => {
                if (e.key !== 'Enter') return
                e.preventDefault()
                const { ready } = takeScans(e.currentTarget.value)
                const value = ready[ready.length - 1] || normalizeTrack(e.currentTarget.value)
                if (ready.length > 1) setTrack(value)
                lookupTrack(value)
              }}
              className="flex-1 rounded-xl px-4 py-3.5 text-sm outline-none font-mono"
              style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
            />
            <button
              type="button"
              title={t('adm_kb_toggle')}
              onClick={() => {
                setShowKb(v => {
                  const next = !v
                  showKbRef.current = next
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
              style={{
                background: showKb ? 'var(--brand-blue)' : 'var(--tg-secondary-bg)',
                color: showKb ? '#fff' : 'var(--tg-hint)',
              }}>
              <Keyboard size={18} />
            </button>
            <button
              type="button"
              onClick={() => lookupTrack()}
              disabled={looking || track.trim().length < 3}
              className="w-12 rounded-xl flex items-center justify-center disabled:opacity-40"
              style={{ background: 'var(--brand-blue)' }}>
              {looking
                ? <span className="w-5 h-5 rounded-full border-2 border-white/40 border-t-white animate-spin" />
                : <ScanLine size={20} color="#fff" />}
            </button>
          </div>
        </div>

        {layoutFix && (
          <div className="rounded-xl p-3 text-xs" style={{ background: '#f59e0b18', color: '#d97706' }}>
            {t('adm_track_fix')}: {layoutFix.from} → {layoutFix.to}
          </div>
        )}

        {promote && (
          <div className="rounded-xl p-3 flex gap-2"
               style={{ background: '#f59e0b18', border: '1px solid #f59e0b40' }}>
            <AlertTriangle size={16} color="#d97706" className="flex-shrink-0 mt-0.5" />
            <div className="min-w-0">
              <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-text)' }}>
                {t('adm_awaiting_hint')}
              </p>
              {lookup.description ? (
                <>
                  <p className="text-xs font-semibold mt-1.5" style={{ color: 'var(--tg-text)' }}>
                    {t('adm_client_desc', { name: lookup.description })}
                  </p>
                  <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                    {t('adm_keep_desc')}
                  </p>
                </>
              ) : null}
            </div>
          </div>
        )}

        {lookup && lookup.action !== 'duplicate' && (
          <>
            <div>
              {!(promote && lookup.description) && (
                <>
                  <p className="text-xs font-semibold mb-2 section-title">{t('adm_category')}</p>
                  <div className="flex flex-wrap gap-2 mb-3">
                    {categories.map(c => (
                      <button key={c.key} type="button" onClick={() => setCategory(c.key === category ? '' : c.key)}
                        className="px-3 py-1.5 rounded-full text-xs font-semibold"
                        style={category === c.key
                          ? { background: 'var(--brand-blue)', color: '#fff' }
                          : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}>
                        {c.label}
                      </button>
                    ))}
                  </div>
                </>
              )}
            </div>

            <div>
              <p className="text-xs font-semibold mb-2 section-title">{t('adm_user')}</p>
              <div className="relative mb-2">
                <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--tg-hint)' }} />
                <input
                  ref={userSearchRef}
                  type="text"
                  value={userQuery}
                  placeholder={t('adm_user_ph')}
                  onChange={e => setUserQuery(e.target.value)}
                  className="w-full rounded-xl pl-9 pr-3 py-3 text-sm outline-none"
                  style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
                />
              </div>

              {userQuery.trim() && !searching && !users.length && (
                <p className="text-xs mb-2" style={{ color: 'var(--tg-hint)' }}>{t('pkg_empty_search')}</p>
              )}
              <UserList
                items={users.length ? users : (freq.length && !userQuery.trim() ? freq : [])}
                selectedId={selected?.user_id}
                onPick={pickUser}
                searchInputRef={userSearchRef}
                hint={searching ? t('adm_searching') : (users.length ? t('adm_found') : t('adm_frequent'))}
                t={t}
              />
            </div>
          </>
        )}

        {error && !confirmOpen && (
          <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
            {error}
          </div>
        )}
      </div>

      <Modal
        open={confirmOpen && !!selected && !!lookup}
        onClose={closeConfirm}
        title={t('adm_confirm_title')}
        noTabBar
        footer={
          <ModalActions
            onCancel={closeConfirm}
            onConfirm={save}
            confirmLabel={saving ? t('adm_saving') : t('adm_confirm_ok')}
            loading={saving}
            disabled={!canSave}
          />
        }
      >
        {selected && lookup && (
          <div className="pb-3">
            <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_track')}</p>
            <p className="font-mono text-sm font-semibold mb-3" style={{ color: 'var(--tg-text)' }}>
              {lookup.track_number}
            </p>
            {category && !(promote && lookup.description) && (
              <>
                <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_category')}</p>
                <p className="text-sm mb-3" style={{ color: 'var(--tg-text)' }}>
                  {categories.find(c => c.key === category)?.label || category}
                </p>
              </>
            )}
            <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_user')}</p>
            <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
              {selected.user_code ? `${selected.user_code} · ` : ''}{selected.full_name || selected.user_id}
            </p>
            <p className="text-xs mt-0.5" style={{ color: 'var(--tg-hint)' }}>
              {selected.phone || '—'} · ID {selected.user_id}
            </p>
            {promote && lookup.description && (
              <>
                <p className="text-xs mb-1 mt-3" style={{ color: 'var(--tg-hint)' }}>{t('adm_client_desc', { name: lookup.description })}</p>
                <p className="text-xs leading-relaxed" style={{ color: '#d97706' }}>
                  {t('adm_keep_desc')}
                </p>
              </>
            )}
            {promote && (
              <p className="text-xs mt-3 leading-relaxed" style={{ color: '#d97706' }}>
                {t('adm_awaiting_hint')}
              </p>
            )}
            {error && (
              <p className="text-xs mt-3" style={{ color: '#ef4444' }}>{error}</p>
            )}
          </div>
        )}
      </Modal>
    </div>
  )
}

function UserList({ items, selectedId, onPick, searchInputRef, hint, t }) {
  if (!items?.length) return null
  // Пока открыт поиск пользователя, не даём строке потерять фокус до click:
  // иначе клавиатура закрывается, список съезжает вниз и палец попадает в поиск.
  // Частый список без фокуса в поиске — без preventDefault, его можно листать.
  const holdSearchFocus = (e) => {
    if (document.activeElement !== searchInputRef?.current) return
    // Держим фокус в поиске до click: клавиатура не закрывается и ряд не уезжает.
    e.preventDefault()
  }
  return (
    <div>
      <p className="text-[11px] mb-1.5" style={{ color: 'var(--tg-hint)' }}>{hint}</p>
      <div className="flex flex-col gap-1.5">
        {items.map(u => (
          <button
            key={u.user_id}
            type="button"
            onMouseDown={holdSearchFocus}
            onPointerDown={holdSearchFocus}
            onClick={() => onPick(u)}
            className="text-left rounded-xl px-3 py-2.5"
            style={selectedId === u.user_id
              ? { background: 'var(--brand-blue)', color: '#fff' }
              : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
          >
            <p className="text-sm font-semibold truncate">
              {u.user_code ? `${u.user_code} · ` : ''}{u.full_name || u.user_id}
            </p>
            <p className="text-[11px] opacity-70">
              {u.phone ? `${u.phone} · ` : ''}{u.cnt != null ? t('adm_today_cnt', { n: u.cnt }) + ' · ' : ''}ID {u.user_id}
            </p>
          </button>
        ))}
      </div>
    </div>
  )
}
