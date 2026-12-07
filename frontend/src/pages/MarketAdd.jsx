import { useState, useRef, useEffect } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, ImagePlus, X, Tag, Info, Loader2 } from 'lucide-react'
import api, { mediaUrl } from '../lib/api'
import useApi from '../hooks/useApi'
import { useTelegram } from '../lib/tg'
import { useT } from '../i18n/LanguageContext'
import { categoryKeys } from '../lib/market'
import { SAFE_BOTTOM } from '../lib/telegramSafeArea'

const MAX_PHOTOS = 6

export default function MarketAdd() {
  const navigate = useNavigate()
  const { id } = useParams()
  const editing = Boolean(id)
  const { t } = useT()
  const { user } = useTelegram()
  const { data: meta } = useApi('market/whoami')
  const { data: existing, loading: loadingItem } = useApi(editing ? `market/${id}` : null)
  const categories = categoryKeys(meta)

  const [form, setForm] = useState({
    title: '', description: '', price: '', currency: 'TJS', category: '', contact: '',
    condition: '', city: '',
  })
  const [askPrice, setAskPrice] = useState(false)
  const [photos, setPhotos] = useState([])
  const [uploading, setUploading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [hydrated, setHydrated] = useState(false)
  const fileRef = useRef(null)

  useEffect(() => {
    if (user?.username) setForm(f => (f.contact ? f : { ...f, contact: `@${user.username}` }))
  }, [user?.username])

  useEffect(() => {
    if (!existing || hydrated) return
    setForm({
      title: existing.title || '',
      description: existing.description || '',
      price: existing.price != null ? String(existing.price) : '',
      currency: existing.currency || 'TJS',
      category: existing.category || '',
      contact: existing.contact || (user?.username ? `@${user.username}` : ''),
      condition: existing.condition || '',
      city: existing.city || '',
    })
    setAskPrice(existing.price == null)
    setPhotos(existing.photos || [])
    setHydrated(true)
  }, [existing, hydrated, user?.username])

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }))

  const handleFiles = async (e) => {
    const files = Array.from(e.target.files || [])
    e.target.value = ''
    if (!files.length) return
    const room = MAX_PHOTOS - photos.length
    if (room <= 0) { setError(t('mkt_err_max', { n: MAX_PHOTOS })); return }

    setUploading(true); setError('')
    try {
      for (const file of files.slice(0, room)) {
        const fd = new FormData()
        fd.append('file', file)
        const res = await api.post('market/upload', fd)
        if (res?.filename) setPhotos(prev => [...prev, res.filename])
      }
    } catch (err) {
      setError(err.message || t('mkt_err_photo'))
    } finally {
      setUploading(false)
    }
  }

  const removePhoto = (name) => setPhotos(prev => prev.filter(p => p !== name))
  const makeCover = (name) => setPhotos((prev) => [name, ...prev.filter((p) => p !== name)])

  const cityLocked = !!meta?.city_locked
  const cityValue = cityLocked ? meta.city : form.city

  const handleSubmit = async () => {
    const title = form.title.trim()
    if (title.length < 2) { setError(t('mkt_err_title')); return }
    if (!photos.length) { setError(t('mkt_err_nophoto')); return }
    if (!form.category) { setError(t('mkt_err_cat')); return }
    if (!form.condition) { setError(t('mkt_err_cond')); return }
    if (!cityValue) { setError(t('mkt_err_city')); return }
    setSaving(true); setError('')
    try {
      const payload = {
        title,
        description: form.description.trim() || undefined,
        price: askPrice || form.price === '' ? null : Number(form.price),
        currency: form.currency,
        category: form.category,
        condition: form.condition,
        city: cityValue,
        contact: form.contact.trim() || undefined,
        photos,
      }
      if (editing) await api.patch(`market/${id}`, payload)
      else await api.post('market', payload)
      navigate('/market')
    } catch (err) {
      setError(err.message || t('mkt_err_place'))
    } finally {
      setSaving(false)
    }
  }

  const inputStyle = { background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }

  if (editing && loadingItem) {
    return (
      <div className="min-h-screen flex items-center justify-center" style={{ background: 'var(--tg-bg)' }}>
        <Loader2 className="animate-spin" style={{ color: 'var(--brand-blue)' }} />
      </div>
    )
  }

  return (
    <div className="min-h-screen animate-fade-in" style={{ background: 'var(--tg-bg)', paddingBottom: `calc(88px + ${SAFE_BOTTOM})` }}>
      <div className="flex items-center gap-3 px-4 pt-4 pb-5">
        <button onClick={() => navigate(-1)}
          className="icon-btn w-9 h-9 rounded-xl flex items-center justify-center">
          <ArrowLeft size={18} style={{ color: 'var(--tg-text)' }} />
        </button>
        <h1 className="text-xl font-bold" style={{ color: 'var(--tg-text)', letterSpacing: '-0.04em' }}>
          {editing ? t('mkt_edit_title') : t('mkt_add_title')}
        </h1>
      </div>

      <div className="px-4 flex flex-col gap-4">
        <div className="flex items-start gap-3 rounded-xl p-3"
          style={{ background: 'var(--brand-blue)15', border: '1px solid var(--brand-blue)30' }}>
          <Info size={16} color="var(--brand-blue)" className="flex-shrink-0 mt-0.5" />
          <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-text)' }}>
            {editing ? t('mkt_edit_tip') : t('mkt_add_tip')}
          </p>
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('mkt_photos', { n: MAX_PHOTOS })}</p>
          <p className="text-[11px] mb-2" style={{ color: 'var(--tg-hint)' }}>{t('mkt_photo_tip')}</p>
          <div className="flex flex-wrap gap-2">
            {photos.map((name, i) => (
              <div key={name} role="button" tabIndex={0}
                onClick={() => makeCover(name)}
                onKeyDown={(e) => { if (e.key === 'Enter') makeCover(name) }}
                className="relative w-20 h-20 rounded-xl overflow-hidden"
                style={{ border: i === 0 ? '2px solid var(--brand-blue)' : '1px solid var(--border)' }}>
                <img src={mediaUrl(name)} alt="" className="w-full h-full object-cover" />
                {i === 0 && (
                  <span className="absolute bottom-0 left-0 right-0 text-[9px] text-center py-0.5 text-white"
                    style={{ background: 'rgba(0,0,0,0.55)' }}>{t('mkt_cover')}</span>
                )}
                <button type="button" onClick={(e) => { e.stopPropagation(); removePhoto(name) }}
                  className="absolute top-0.5 right-0.5 w-5 h-5 rounded-full flex items-center justify-center"
                  style={{ background: 'rgba(0,0,0,0.6)' }}>
                  <X size={12} color="#fff" />
                </button>
              </div>
            ))}
            {photos.length < MAX_PHOTOS && (
              <button onClick={() => fileRef.current?.click()} disabled={uploading}
                className="w-20 h-20 rounded-xl flex flex-col items-center justify-center gap-1"
                style={{ background: 'var(--tg-secondary-bg)', border: '1px dashed var(--border)' }}>
                {uploading
                  ? <Loader2 size={20} className="animate-spin" style={{ color: 'var(--brand-blue)' }} />
                  : <ImagePlus size={20} style={{ color: 'var(--tg-hint)' }} />}
                <span className="text-[10px]" style={{ color: 'var(--tg-hint)' }}>{t('mkt_add_photo')}</span>
              </button>
            )}
          </div>
          <input ref={fileRef} type="file" accept="image/*" multiple className="hidden" onChange={handleFiles} />
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('mkt_name')}</p>
          <input type="text" placeholder={t('mkt_name_ph')}
            value={form.title} onChange={e => set('title', e.target.value)}
            className="w-full rounded-xl px-4 py-3.5 text-sm outline-none" style={inputStyle} maxLength={140} />
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('mkt_cat')} *</p>
          <div className="flex flex-wrap gap-2">
            {categories.map((key) => (
              <button key={key} type="button" onClick={() => set('category', key)}
                className="mkt-pick px-3 py-1.5 rounded-full text-xs font-medium inline-flex items-center gap-1"
                style={form.category === key
                  ? { background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}>
                <Tag size={11} /> {t(`mkt_cat_${key}`)}
              </button>
            ))}
          </div>
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('mkt_cond')} *</p>
          <div className="flex gap-2">
            {[
              { id: 'new', label: t('mkt_cond_new') },
              { id: 'used', label: t('mkt_cond_used') },
            ].map((c) => (
              <button key={c.id} type="button" onClick={() => set('condition', c.id)}
                className="mkt-pick px-3 py-1.5 rounded-full text-xs font-medium"
                style={form.condition === c.id
                  ? { background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}>
                {c.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('mkt_city_pick')} *</p>
          {cityLocked ? (
            <div className="card px-4 py-3">
              <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
                {t(`mkt_city_${meta.city}`)}
              </p>
              <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>{t('mkt_city_locked')}</p>
            </div>
          ) : (
            <div className="flex gap-2">
              {[
                { id: 'khujand', label: t('mkt_city_khujand') },
                { id: 'spitamen', label: t('mkt_city_spitamen') },
              ].map((c) => (
                <button key={c.id} type="button" onClick={() => set('city', c.id)}
                  className="mkt-pick px-3 py-1.5 rounded-full text-xs font-medium"
                  style={form.city === c.id
                    ? { background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }
                    : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}>
                  {c.label}
                </button>
              ))}
            </div>
          )}
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('mkt_price')}</p>
          <div className="flex gap-2">
            <input type="number" inputMode="decimal" placeholder={t('mkt_price_ph')}
              value={askPrice ? '' : form.price}
              disabled={askPrice}
              onChange={e => { setAskPrice(false); set('price', e.target.value) }}
              className="flex-1 rounded-xl px-4 py-3.5 text-sm outline-none disabled:opacity-40" style={inputStyle} min="0" />
            <button type="button" onClick={() => { setAskPrice((v) => !v); set('price', '') }}
              className="px-3 rounded-xl text-xs font-semibold"
              style={askPrice
                ? { background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }
                : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}>
              {t('mkt_price_deal')}
            </button>
            <select value={form.currency} onChange={e => set('currency', e.target.value)}
              className="rounded-xl px-3 py-3.5 text-sm outline-none" style={inputStyle}>
              <option value="TJS">смн</option>
              <option value="USD">$</option>
              <option value="RUB">₽</option>
            </select>
          </div>
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('mkt_desc')}</p>
          <textarea rows={4} placeholder={t('mkt_desc_ph')}
            value={form.description} onChange={e => set('description', e.target.value)}
            className="w-full rounded-xl px-4 py-3 text-sm outline-none resize-none" style={inputStyle} />
        </div>

        <div>
          <p className="text-xs font-semibold mb-2 section-title">{t('mkt_contact')}</p>
          <input type="text" placeholder={t('mkt_contact_ph')}
            value={form.contact} onChange={e => set('contact', e.target.value)}
            className="w-full rounded-xl px-4 py-3.5 text-sm outline-none" style={inputStyle} />
        </div>

        {error && (
          <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
            {error}
          </div>
        )}
      </div>

      <div className="fixed bottom-0 left-0 right-0 z-50 px-4 pt-3"
        style={{
          background: 'var(--tg-bg)',
          borderTop: '1px solid var(--border)',
          paddingBottom: `calc(12px + ${SAFE_BOTTOM})`,
          boxShadow: '0 -4px 16px rgba(0,0,0,0.08)',
        }}>
        <button onClick={handleSubmit} disabled={saving || uploading || form.title.trim().length < 2 || !photos.length || !form.category || !form.condition || !cityValue}
          className="w-full py-4 rounded-2xl font-semibold text-sm disabled:opacity-40 flex items-center justify-center gap-2"
          style={{ background: 'var(--brand-blue)', color: 'var(--air-ink, #16131C)' }}>
          {saving ? t('mkt_sending') : t('mkt_send_mod')}
        </button>
      </div>
    </div>
  )
}
