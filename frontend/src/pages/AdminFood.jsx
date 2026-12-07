import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import { foodPhoto } from '../lib/foodPhoto'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import { useT } from '../i18n/LanguageContext'

export default function AdminFood() {
  const navigate = useNavigate()
  const { t } = useT()
  const { data, loading, error, reload } = useApi('admin/food/venues')
  const venues = Array.isArray(data) ? data : []
  const [name, setName] = useState('')
  const [photo, setPhoto] = useState(null)
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState('')

  const save = async () => {
    setSaving(true)
    setErr('')
    const body = new FormData()
    body.append('name', name.trim())
    if (photo) body.append('photo', photo)
    try {
      const created = await api.post('admin/food/venues', body)
      setName('')
      setPhoto(null)
      await reload()
      if (created?.id) navigate(`/admin/food/${created.id}`)
    } catch (e) {
      setErr(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <AdminGate>
      <div className="min-h-screen pb-10" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_food')} subtitle={t('adm_food_sub')} back="/admin" />
        <div className="px-4 flex flex-col gap-3">
          {(error || err) && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error || err}</div>
          )}
          <div className="card p-4 flex flex-col gap-3">
            <label className="block">
              <span className="text-xs font-semibold" style={{ color: 'var(--tg-text)' }}>{t('adm_food_name')}</span>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="mt-1.5 w-full rounded-xl px-3 py-2.5 text-sm outline-none"
                style={{ background: 'var(--tg-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
              />
            </label>
            <label className="block">
              <span className="text-xs font-semibold" style={{ color: 'var(--tg-text)' }}>{t('adm_food_sign')}</span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => setPhoto(e.target.files?.[0] || null)}
                className="mt-1.5 block w-full text-xs"
              />
            </label>
            <button
              type="button"
              disabled={saving || !name.trim()}
              onClick={save}
              className="py-3 rounded-xl text-sm font-semibold text-white disabled:opacity-50"
              style={{ background: 'var(--brand-blue)' }}
            >
              {saving ? t('adm_saving') : t('adm_food_add')}
            </button>
          </div>

          {loading && !venues.length && <Loader />}
          {!loading && !venues.length && (
            <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_food_empty')}</p>
          )}
          {venues.map((venue) => (
            <button
              key={venue.id}
              type="button"
              onClick={() => navigate(`/admin/food/${venue.id}`)}
              className="rounded-2xl overflow-hidden text-left"
              style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
            >
              {venue.sign_photo && (
                <img src={foodPhoto(venue.sign_photo)} alt="" className="w-full h-28 object-cover" />
              )}
              <p className="px-4 py-3 text-sm font-bold" style={{ color: 'var(--tg-text)' }}>{venue.name}</p>
            </button>
          ))}
        </div>
      </div>
    </AdminGate>
  )
}
