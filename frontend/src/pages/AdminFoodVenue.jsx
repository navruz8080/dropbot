import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Trash2 } from 'lucide-react'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import { foodPhoto } from '../lib/foodPhoto'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import { useT } from '../i18n/LanguageContext'

export default function AdminFoodVenue() {
  const { venueId } = useParams()
  const { t, dateLocale } = useT()
  const { data, loading, error, reload } = useApi(venueId ? `admin/food/venues/${venueId}` : null)
  const [name, setName] = useState('')
  const [price, setPrice] = useState('')
  const [photo, setPhoto] = useState(null)
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState('')

  const field = {
    background: 'var(--tg-bg)',
    border: '1px solid var(--border)',
    color: 'var(--tg-text)',
  }

  const saveDish = async () => {
    setSaving(true)
    setErr('')
    const body = new FormData()
    body.append('name', name.trim())
    body.append('price', price.replace(',', '.'))
    if (photo) body.append('photo', photo)
    try {
      await api.post(`admin/food/venues/${venueId}/dishes`, body)
      setName('')
      setPrice('')
      setPhoto(null)
      await reload()
    } catch (e) {
      setErr(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  const removeDish = async (id) => {
    setErr('')
    try {
      await api.delete(`admin/food/dishes/${id}`)
      await reload()
    } catch (e) {
      setErr(e.message || t('adm_err_save'))
    }
  }

  const removeVenue = async () => {
    setErr('')
    try {
      await api.delete(`admin/food/venues/${venueId}`)
      window.history.back()
    } catch (e) {
      setErr(e.message || t('adm_err_save'))
    }
  }

  if (loading && !data) return <Loader full />

  return (
    <AdminGate>
      <div className="min-h-screen pb-10" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={data?.name || t('adm_hub_food')} subtitle={t('adm_food_menu')} back="/admin/food" />
        <div className="px-4 flex flex-col gap-3">
          {(error || err) && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error || err}</div>
          )}
          {data?.sign_photo && (
            <img src={foodPhoto(data.sign_photo)} alt="" className="w-full h-36 object-cover rounded-2xl" />
          )}

          <div className="card p-4 flex flex-col gap-3">
            <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>{t('adm_food_dish_add')}</p>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t('adm_food_dish')} className="w-full rounded-xl px-3 py-2.5 text-sm outline-none" style={field} />
            <input value={price} onChange={(e) => setPrice(e.target.value)} inputMode="decimal" placeholder={t('adm_food_price')} className="w-full rounded-xl px-3 py-2.5 text-sm outline-none" style={field} />
            <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setPhoto(e.target.files?.[0] || null)} className="block w-full text-xs" />
            <button type="button" disabled={saving || !name.trim() || !price.trim()} onClick={saveDish} className="py-3 rounded-xl text-sm font-semibold text-white disabled:opacity-50" style={{ background: 'var(--brand-blue)' }}>
              {saving ? t('adm_saving') : t('adm_food_dish_add')}
            </button>
          </div>

          {!data?.dishes?.length && (
            <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_food_menu_empty')}</p>
          )}
          {(data?.dishes || []).map((dish) => (
            <div key={dish.id} className="rounded-2xl overflow-hidden flex" style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}>
              {dish.photo && <img src={foodPhoto(dish.photo)} alt="" className="w-20 h-20 object-cover flex-shrink-0" />}
              <div className="flex-1 min-w-0 px-3 py-2">
                <p className="text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>{dish.name}</p>
                <p className="text-xs mt-1" style={{ color: 'var(--tg-hint)' }}>
                  {Number(dish.price).toLocaleString(dateLocale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} {t('adm_cost_currency')}
                </p>
              </div>
              <button type="button" onClick={() => removeDish(dish.id)} className="px-3" aria-label={t('adm_food_delete')}>
                <Trash2 size={16} color="#ef4444" />
              </button>
            </div>
          ))}

          <button type="button" onClick={removeVenue} className="py-3 rounded-xl text-sm font-semibold" style={{ background: '#ef44441a', color: '#ef4444' }}>
            {t('adm_food_delete_venue')}
          </button>
        </div>
      </div>
    </AdminGate>
  )
}
