import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Package, Info, ClipboardPaste, Check, WandSparkles } from 'lucide-react'
import api from '../lib/api'
import { hasCyrillic, isCompleteTrack, normalizeTrack, suggestLatinTrack } from '../lib/trackFormat'
import { useT } from '../i18n/LanguageContext'

export default function AddPackage() {
  const navigate = useNavigate()
  const { t } = useT()
  const [form, setForm] = useState({ track_number: '', description: '' })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const track = form.track_number
  const canPaste = typeof navigator !== 'undefined' && !!navigator.clipboard?.readText

  /* Трек часто набирают в русской раскладке: YT… превращается в НЕ… */
  const latin = useMemo(() => (hasCyrillic(track) ? suggestLatinTrack(track) : null), [track])
  const trackOk = isCompleteTrack(track)

  const setTrack = (raw) => {
    setError('')
    setForm(f => ({ ...f, track_number: normalizeTrack(raw) }))
  }

  const pasteTrack = async () => {
    try {
      const text = await navigator.clipboard.readText()
      if (text?.trim()) setTrack(text)
    } catch {
      setError(t('pkg_paste_fail'))
    }
  }

  const handleSubmit = async () => {
    const value = normalizeTrack(track)
    if (!value) { setError(t('pkg_err_track')); return }
    if (hasCyrillic(value)) { setError(t('pkg_err_cyrillic')); return }
    if (value.length < 3) { setError(t('pkg_err_track_short')); return }

    setSaving(true); setError('')
    try {
      await api.post('packages/add', { track_number: value, description: form.description.trim() || undefined })
      window.Telegram?.WebApp?.HapticFeedback?.notificationOccurred?.('success')
      navigate('/packages')
    } catch (e) {
      setError(e.status === 409 ? t('pkg_err_dup') : (e.message || t('pkg_err_add')))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>

      <div className="flex items-center gap-3 px-4 pt-4 pb-5">
        <button onClick={() => navigate(-1)}
          className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center">
          <ArrowLeft size={18} style={{ color: 'var(--tg-text)' }} />
        </button>
        <h1 className="text-xl font-bold" style={{ color: 'var(--tg-text)' }}>{t('pkg_add_title')}</h1>
      </div>

      <div className="px-4 flex flex-col gap-4">

        <div className="flex items-start gap-3 rounded-xl p-3"
             style={{ background: 'var(--brand-blue)' + '15', border: '1px solid var(--brand-blue)' + '30' }}>
          <Info size={16} color="var(--brand-blue)" className="flex-shrink-0 mt-0.5" />
          <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-text)' }}>
            {t('pkg_add_tip')}
          </p>
        </div>

        <div>
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs font-semibold section-title">{t('pkg_track_req')}</p>
            {canPaste && (
              <button type="button" onClick={pasteTrack}
                className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold active:opacity-70"
                style={{ background: 'var(--tg-secondary-bg)', color: 'var(--brand-blue)', border: '1px solid var(--border)' }}>
                <ClipboardPaste size={13} />
                {t('pkg_paste')}
              </button>
            )}
          </div>
          <input type="text" placeholder={t('pkg_track_ph')}
            value={track}
            onChange={e => setTrack(e.target.value)}
            className="w-full rounded-xl px-4 py-3.5 text-sm outline-none font-mono"
            style={{
              background: 'var(--tg-secondary-bg)',
              border: `1px solid ${trackOk ? '#10b981' : 'var(--border)'}`,
              color: 'var(--tg-text)',
            }}
            autoComplete="off" autoCapitalize="characters" />

          {trackOk && !latin?.fixed && (
            <p className="flex items-center gap-1.5 text-xs mt-2 font-medium" style={{ color: '#10b981' }}>
              <Check size={13} /> {t('pkg_track_ok')}
            </p>
          )}

          {latin?.fixed && (
            <div className="mt-2 rounded-xl p-3" style={{ background: '#f59e0b18', border: '1px solid #f59e0b40' }}>
              <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-text)' }}>
                {t('pkg_track_layout_t')}
              </p>
              <button type="button" onClick={() => setTrack(latin.track)}
                className="mt-2 w-full flex items-center justify-center gap-2 py-2.5 rounded-lg text-xs font-bold text-white active:opacity-85"
                style={{ background: '#f59e0b' }}>
                <WandSparkles size={14} />
                {t('pkg_track_layout_fix', { track: latin.track })}
              </button>
            </div>
          )}
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('pkg_desc_opt')}</p>
          <input type="text" placeholder={t('pkg_desc_ph')}
            value={form.description}
            onChange={e => setForm(f => ({ ...f, description: e.target.value }))}
            className="w-full rounded-xl px-4 py-3.5 text-sm outline-none"
            style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }} />
        </div>

        {error && (
          <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
            {error}
          </div>
        )}

        <button onClick={handleSubmit} disabled={saving || !track.trim()}
          className="w-full py-4 rounded-2xl text-white font-semibold text-sm disabled:opacity-40 flex items-center justify-center gap-2"
          style={{ background: 'var(--brand-blue)' }}>
          <Package size={18} />
          {saving ? t('pkg_adding') : t('pkg_add_btn')}
        </button>
      </div>
    </div>
  )
}
