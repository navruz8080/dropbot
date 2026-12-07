import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import StatusBadge from '../components/StatusBadge'
import Loader from '../components/Loader'
import { useT } from '../i18n/LanguageContext'

function num(raw) {
  const value = Number(String(raw ?? '').replace(',', '.'))
  return Number.isFinite(value) ? value : 0
}

function money(n, locale) {
  return Number(n || 0).toLocaleString(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

const fieldStyle = {
  background: 'var(--tg-bg)',
  border: '1px solid var(--border)',
  color: 'var(--tg-text)',
}

function Field({ label, hint, value, onChange, inputMode = 'decimal' }) {
  return (
    <label className="block">
      <span className="text-xs font-semibold" style={{ color: 'var(--tg-text)' }}>{label}</span>
      {hint && <span className="block text-[11px] mt-0.5 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{hint}</span>}
      <input
        type="text"
        inputMode={inputMode}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1.5 w-full rounded-xl px-3 py-2.5 text-sm outline-none"
        style={fieldStyle}
      />
    </label>
  )
}

export default function AdminShipmentForm() {
  const { shipmentId } = useParams()
  const isNew = !shipmentId
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { data: shipment, loading: loadingOne, error: loadError } = useApi(
    isNew ? null : `admin/shipments/${shipmentId}`,
  )
  const { data: pool, loading: loadingPool } = useApi(
    'admin/shipments/pick',
    isNew ? undefined : { shipment_id: Number(shipmentId) },
  )
  const boxes = Array.isArray(pool) ? pool : []
  const [selected, setSelected] = useState([])
  const [query, setQuery] = useState('')
  const [places, setPlaces] = useState('')
  const [placeRate, setPlaceRate] = useState('')
  const [weight, setWeight] = useState('')
  const [kgRate, setKgRate] = useState('')
  const [internal, setInternal] = useState('')
  const [local, setLocal] = useState('')
  const [extras, setExtras] = useState([{ title: '', amount: '' }])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const hydrated = useRef(false)

  useEffect(() => {
    if (isNew || !shipment || hydrated.current) return undefined
    hydrated.current = true
    setSelected((shipment.boxes || []).map((box) => box.id))
    setPlaces(shipment.places ? String(shipment.places) : '')
    setPlaceRate(shipment.rate_per_place ? String(shipment.rate_per_place) : '')
    setWeight(shipment.weight_kg ? String(shipment.weight_kg) : '')
    setKgRate(shipment.rate_per_kg ? String(shipment.rate_per_kg) : '')
    setInternal(shipment.internal_delivery ? String(shipment.internal_delivery) : '')
    setLocal(shipment.local_cost == null ? '' : String(shipment.local_cost))
    setExtras(
      shipment.extras?.length
        ? shipment.extras.map((item) => ({ title: item.title, amount: String(item.amount) }))
        : [{ title: '', amount: '' }],
    )
    return undefined
  }, [isNew, shipment])

  const suggested = useMemo(() => {
    const byId = new Map(boxes.map((box) => [box.id, Number(box.weight_kg) || 0]))
    return selected.reduce((sum, id) => sum + (byId.get(id) || 0), 0)
  }, [boxes, selected])

  const shown = boxes.filter((box) => {
    const q = query.trim().toLowerCase()
    if (!q) return true
    return String(box.box_code || '').toLowerCase().includes(q)
      || String(box.pvz_name || '').toLowerCase().includes(q)
  })

  const extrasSum = extras.reduce((sum, item) => sum + num(item.amount), 0)
  const before = Math.round((
    num(places) * num(placeRate) + num(weight) * num(kgRate) + num(internal) + extrasSum
  ) * 100) / 100
  const total = local === '' ? before : Math.round((before + num(local)) * 100) / 100

  const toggle = (id) => {
    setSelected((curr) => (curr.includes(id) ? curr.filter((item) => item !== id) : [...curr, id]))
  }

  const save = async () => {
    setSaving(true)
    setError('')
    const body = {
      box_ids: selected,
      places: Math.round(num(places)),
      rate_per_place: num(placeRate),
      weight_kg: num(weight),
      rate_per_kg: num(kgRate),
      internal_delivery: num(internal),
      local_cost: local === '' ? null : num(local),
      extras: extras
        .map((item) => ({ title: item.title.trim(), amount: num(item.amount) }))
        .filter((item) => item.title || item.amount),
    }
    try {
      if (isNew) await api.post('admin/shipments', body)
      else await api.put(`admin/shipments/${shipmentId}`, body)
      navigate('/admin/shipments')
    } catch (e) {
      setError(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  const remove = async () => {
    if (isNew) return
    setSaving(true)
    setError('')
    try {
      await api.delete(`admin/shipments/${shipmentId}`)
      navigate('/admin/shipments')
    } catch (e) {
      setError(e.message || t('adm_err_save'))
      setSaving(false)
    }
  }

  if ((!isNew && loadingOne) || (loadingPool && !boxes.length)) return <Loader full />

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader
          title={isNew ? t('adm_ship_new') : t('adm_ship_name', { n: shipmentId })}
          subtitle={t('adm_ship_sub')}
          back="/admin/shipments"
        />
        <div className="px-4 flex flex-col gap-3">
          {(loadError || error) && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {loadError || error}
            </div>
          )}

          <div>
            <p className="text-xs font-semibold" style={{ color: 'var(--tg-text)' }}>{t('adm_ship_boxes')}</p>
            <p className="text-[11px] mt-0.5 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{t('adm_ship_boxes_hint')}</p>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('adm_ship_search')}
              className="mt-2 w-full rounded-xl px-3 py-2.5 text-sm outline-none"
              style={fieldStyle}
            />
          </div>

          <div className="flex flex-col gap-1.5 max-h-64 overflow-y-auto">
            {!shown.length && (
              <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_ship_none_boxes')}</p>
            )}
            {shown.map((box) => {
              const on = selected.includes(box.id)
              return (
                <button
                  key={box.id}
                  type="button"
                  onClick={() => toggle(box.id)}
                  className="rounded-xl px-3 py-2.5 text-left"
                  style={{
                    background: on ? '#2B5CE614' : 'var(--tg-secondary-bg)',
                    border: on ? '1px solid #2B5CE6' : '1px solid transparent',
                  }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>{box.box_code}</span>
                    <StatusBadge status={box.status} />
                  </div>
                  <p className="text-[11px] mt-1" style={{ color: 'var(--tg-hint)' }}>
                    {box.pvz_prefix ? `${box.pvz_prefix} · ` : ''}{box.pvz_name || '—'}
                    {` · ${Number(box.weight_kg || 0).toFixed(2)} кг`}
                  </p>
                </button>
              )
            })}
          </div>

          <button
            type="button"
            onClick={() => setWeight(suggested ? String(Math.round(suggested * 1000) / 1000) : '')}
            className="text-xs font-semibold text-left"
            style={{ color: 'var(--brand-blue)' }}
          >
            {t('adm_ship_use_weight', { kg: suggested.toFixed(2) })}
          </button>

          <Field label={t('adm_ship_places')} hint={t('adm_ship_places_hint')} value={places} onChange={setPlaces} inputMode="numeric" />
          <Field label={t('adm_ship_place_rate')} value={placeRate} onChange={setPlaceRate} />
          <Field label={t('adm_ship_kg')} hint={t('adm_ship_kg_hint')} value={weight} onChange={setWeight} />
          <Field label={t('adm_ship_kg_rate')} value={kgRate} onChange={setKgRate} />
          <Field label={t('adm_ship_internal')} value={internal} onChange={setInternal} />

          <div>
            <p className="text-xs font-semibold" style={{ color: 'var(--tg-text)' }}>{t('adm_ship_extras')}</p>
            <div className="flex flex-col gap-2 mt-2">
              {extras.map((item, index) => (
                <div key={index} className="flex gap-2">
                  <input
                    type="text"
                    value={item.title}
                    placeholder={t('adm_ship_extra_ph')}
                    onChange={(e) => setExtras((curr) => curr.map((row, i) => i === index ? { ...row, title: e.target.value } : row))}
                    className="flex-1 rounded-xl px-3 py-2.5 text-sm outline-none"
                    style={fieldStyle}
                  />
                  <input
                    type="text"
                    inputMode="decimal"
                    value={item.amount}
                    onChange={(e) => setExtras((curr) => curr.map((row, i) => i === index ? { ...row, amount: e.target.value } : row))}
                    className="w-24 rounded-xl px-3 py-2.5 text-sm outline-none"
                    style={fieldStyle}
                  />
                </div>
              ))}
            </div>
            <button
              type="button"
              onClick={() => setExtras((curr) => [...curr, { title: '', amount: '' }])}
              className="mt-2 text-xs font-semibold"
              style={{ color: 'var(--brand-blue)' }}
            >
              {t('adm_ship_add_extra')}
            </button>
          </div>

          <Field label={t('adm_ship_local')} hint={t('adm_ship_local_hint')} value={local} onChange={setLocal} />

          <div className="flex items-baseline justify-between">
            <span className="text-xs font-semibold" style={{ color: 'var(--tg-hint)' }}>
              {local === '' ? t('adm_ship_before') : t('adm_ship_sum')}
            </span>
            <span className="text-sm font-bold" style={{ color: 'var(--tg-text)' }}>
              {money(total, dateLocale)} {t('adm_cost_currency')}
            </span>
          </div>

          <button
            type="button"
            onClick={save}
            disabled={saving || !selected.length}
            className="py-3 rounded-xl text-sm font-semibold text-white disabled:opacity-60"
            style={{ background: 'var(--brand-blue)' }}
          >
            {saving ? t('adm_saving') : t('adm_ship_save')}
          </button>

          {!isNew && (
            <button
              type="button"
              onClick={remove}
              disabled={saving}
              className="py-3 rounded-xl text-sm font-semibold disabled:opacity-60"
              style={{ background: '#ef44441a', color: '#ef4444' }}
            >
              {t('adm_ship_delete')}
            </button>
          )}
        </div>
      </div>
    </AdminGate>
  )
}
