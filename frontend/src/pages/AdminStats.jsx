import { lazy, Suspense, useMemo, useState } from 'react'
import useApi from '../hooks/useApi'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import { useT } from '../i18n/LanguageContext'

const Charts = lazy(() => import('../components/admin/StatsCharts'))

function ChartsSlot(props) {
  return (
    <Suspense fallback={<div className="h-32 w-full" />}>
      <Charts {...props} />
    </Suspense>
  )
}

function statusName(t, status) {
  const label = status ? t(`st_${status}`) : ''
  return !label || label === `st_${status}` ? (status || '') : label
}

export default function AdminStats() {
  const { t, dateLocale } = useT()
  const { data: s, loading, error } = useApi('admin/stats')
  const [daysN, setDaysN] = useState(14)

  const daily = s?.daily || []
  const slice = useMemo(() => daily.slice(-daysN), [daily, daysN])
  const createdSum = slice.reduce((sum, d) => sum + Number(d.created || 0), 0)
  const issuedSum = slice.reduce((sum, d) => sum + Number(d.issued || 0), 0)
  const createdAvg = slice.length ? createdSum / slice.length : 0
  const issuedAvg = slice.length ? issuedSum / slice.length : 0

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_stats')} subtitle={t('adm_stats_sub')} />
        <div className="px-4 flex flex-col gap-3">
          {loading && <Loader />}
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error}</div>
          )}
          {s && (
            <>
              <p className="adm-section">{t('adm_stats_pipeline')}</p>
              <Pipeline
                rows={(s.now || []).map((row) => ({
                  status: row.status,
                  label: statusName(t, row.status),
                  count: Number(row.count || 0),
                }))}
                totalLabel={t('adm_stats_packages')}
              />

              <p className="adm-section">{t('adm_stats_today')}</p>
              <p className="text-[11px] -mt-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_stats_today_hint')}</p>
              <div className="grid grid-cols-2 gap-2">
                <Stat label={t('adm_stats_iu_today')} value={s.iu_today} />
                <Stat label={t('adm_stats_issued_today')} value={s.issued_today} />
                <Stat label={t('adm_stats_new_pkg')} value={s.packages_today} />
                <Stat label={t('adm_stats_registered')} value={s.registered_today} />
                <Stat label={t('adm_stats_visits')} value={s.visits_today} />
                <Stat label={t('adm_stats_visitors')} value={s.visitors_today} />
              </div>

              <p className="adm-section">{t('adm_stats_total')}</p>
              <div className="grid grid-cols-2 gap-2">
                <Stat label={t('adm_stats_users')} value={s.users} />
                <Stat label={t('adm_stats_packages')} value={s.packages} />
                <IssuedKg total={s.issued_kg} totalCount={s.issued_count} months={s.issued_months} t={t} />
              </div>

              <HourWave
                title={t('adm_stats_wave')}
                empty={t('adm_stats_wave_empty')}
                t={t}
                ranges={[
                  {
                    key: 'today',
                    label: t('adm_stats_wave_today'),
                    rows: s.hours_today || [],
                    peak: s.peak_hour_today,
                    hint: t('adm_stats_wave_hint_today'),
                  },
                  {
                    key: '14d',
                    label: t('adm_stats_wave_14d'),
                    rows: s.hours || [],
                    peak: s.peak_hour,
                    hint: t('adm_stats_wave_hint_14d'),
                  },
                ]}
                modes={[
                  { key: 'visits', label: t('adm_stats_src_all'), valueKey: 'visits', uniqueKey: 'unique', unit: t('adm_stats_hour_visits') },
                  { key: 'bot', label: t('adm_stats_src_bot'), valueKey: 'bot', unit: t('adm_stats_hour_visits') },
                  { key: 'miniapp', label: t('adm_stats_src_app'), valueKey: 'miniapp', unit: t('adm_stats_hour_visits') },
                ]}
              />

              <HourWave
                title={t('adm_stats_actions')}
                empty={t('adm_stats_actions_empty')}
                t={t}
                ranges={[
                  { key: 'today', label: t('adm_stats_wave_today'), rows: s.hours_actions_today || [], hint: t('adm_stats_actions_hint_today') },
                  { key: '14d', label: t('adm_stats_wave_14d'), rows: s.hours_actions || [], hint: t('adm_stats_actions_hint_14d') },
                ]}
                modes={[
                  { key: 'reg', label: t('adm_stats_registered'), valueKey: 'reg', unit: t('adm_stats_hour_reg') },
                  { key: 'pkg', label: t('adm_stats_new_pkg'), valueKey: 'pkg', unit: t('adm_stats_hour_pkg') },
                ]}
              />

              <p className="adm-section">{t('adm_stats_chart')}</p>
              <div className="adm-panel">
                <p className="adm-metric-label mb-3">{t('adm_stats_chart_hint')}</p>
                <div className="flex gap-1.5 mb-3">
                  {[7, 14, 30].map((n) => (
                    <button
                      key={n}
                      type="button"
                      onClick={() => setDaysN(n)}
                      className="adm-pill"
                      data-on={daysN === n ? '1' : '0'}
                    >
                      {n}{t('adm_stats_days_short')}
                    </button>
                  ))}
                </div>
                <div className="adm-legend mb-2">
                  <span><i style={{ background: 'var(--chart-a, var(--tg-text))' }} />{t('adm_stats_new')}</span>
                  <span><i style={{ background: 'var(--chart-b, var(--brand-blue))' }} />{t('adm_stats_issued_series')}</span>
                </div>
                <ChartsSlot
                  view="daily"
                  rows={slice}
                  dateLocale={dateLocale}
                  createdLabel={t('adm_stats_new')}
                  issuedLabel={t('adm_stats_issued_series')}
                />
                <div className="grid grid-cols-2 gap-3 mt-3">
                  <Mini label={`${t('adm_stats_new')} · ${t('adm_stats_sum')}`} value={createdSum} />
                  <Mini label={`${t('adm_stats_new')} · ${t('adm_stats_avg')}`} value={createdAvg.toFixed(1)} />
                  <Mini label={`${t('adm_stats_issued_series')} · ${t('adm_stats_sum')}`} value={issuedSum} />
                  <Mini label={`${t('adm_stats_issued_series')} · ${t('adm_stats_avg')}`} value={issuedAvg.toFixed(1)} />
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </AdminGate>
  )
}

function fmtHour(h) {
  const n = Number(h)
  if (!Number.isFinite(n)) return ''
  return `${String(n).padStart(2, '0')}:00`
}

function HourWave({ title, hint, empty, modes, t, ranges }) {
  const [src, setSrc] = useState(modes[0]?.key)
  const [rangeKey, setRangeKey] = useState(ranges?.[0]?.key)
  const [picked, setPicked] = useState(null)
  const range = ranges?.find((m) => m.key === rangeKey) || ranges?.[0]
  const mode = modes.find((m) => m.key === src) || modes[0]
  const key = mode?.valueKey || 'n'
  const raw = range?.rows || mode?.rows || []
  const hintText = range?.hint || hint
  const rows = Array.from({ length: 24 }, (_, hour) => {
    const found = raw.find((h) => Number(h.hour) === hour)
    return found || { hour, [key]: 0 }
  })
  const values = rows.map((d) => Number(d[key] || 0))
  const total = values.reduce((a, b) => a + b, 0)
  const peakIdx = values.reduce((best, v, i) => (v > values[best] ? i : best), 0)
  const peakHour = total > 0 ? rows[peakIdx]?.hour : null
  const selected = rows.find((d) => d.hour === picked)
    || rows.find((d) => d.hour === peakHour)
    || rows[0]
  const unique = mode?.uniqueKey ? Number(selected?.[mode.uniqueKey] || 0) : 0

  return (
    <>
      <p className="adm-section">{title}</p>
      <div className="adm-panel">
        {hintText && (
          <p className="text-[11px] mb-2" style={{ color: 'var(--tg-hint)' }}>{hintText}</p>
        )}
        {ranges?.length > 1 && (
          <div className="flex flex-wrap gap-1.5 mb-2">
            {ranges.map((r) => (
              <button
                key={r.key}
                type="button"
                onClick={() => { setRangeKey(r.key); setPicked(null) }}
                className="adm-pill"
                data-on={rangeKey === r.key ? '1' : '0'}
              >
                {r.label}
              </button>
            ))}
          </div>
        )}
        <div className="flex flex-wrap gap-1.5 mb-2">
          {modes.map((m) => (
            <button
              key={m.key}
              type="button"
              onClick={() => { setSrc(m.key); setPicked(null) }}
              className="adm-pill"
              data-on={src === m.key ? '1' : '0'}
            >
              {m.label}{m.note ? ` · ${m.note}` : ''}
            </button>
          ))}
        </div>

        {total === 0 ? (
          <p className="text-xs py-6 text-center" style={{ color: 'var(--tg-hint)' }}>{empty}</p>
        ) : (
          <>
            <div className="flex items-end justify-between mb-2">
              <div>
                <p className="text-xs" style={{ color: 'var(--tg-hint)' }}>{fmtHour(selected?.hour)}</p>
                <p className="text-[10px]" style={{ color: 'var(--tg-hint)' }}>{mode?.unit}</p>
              </div>
              <div className="text-right">
                <p className="text-xl font-bold leading-none" style={{ color: 'var(--tg-text)' }}>
                  {selected?.[key] || 0}
                </p>
                {unique ? (
                  <p className="text-[10px] mt-1" style={{ color: 'var(--tg-hint)' }}>
                    {unique} {t('adm_stats_hour_unique')}
                  </p>
                ) : null}
              </div>
            </div>
            <ChartsSlot
              view="hours"
              chartId={`${rangeKey}-${key}`}
              rows={rows}
              dataKey={key}
              label={mode?.label || ''}
              selectedHour={selected?.hour}
              onPick={setPicked}
            />
            <div className="grid grid-cols-2 gap-2 mt-3">
              <Mini label={t('adm_stats_on_chart')} value={total} />
              <Mini label={t('adm_stats_peak_label')} value={peakHour != null ? fmtHour(peakHour) : '—'} />
            </div>
          </>
        )}
      </div>
    </>
  )
}

function monthLabel(ym, t) {
  const [year, month] = String(ym || '').split('-')
  const n = Number(month)
  if (!year || n < 1 || n > 12) return ym || ''
  const name = t(`adm_month_${n}`)
  const titled = name ? name.charAt(0).toUpperCase() + name.slice(1) : ym
  return `${titled} ${year}`
}

function IssuedKg({ total, totalCount, months, t }) {
  const [picked, setPicked] = useState('all')
  const row = (months || []).find((item) => item.month === picked)
  const kg = picked === 'all' || !row ? Number(total || 0) : Number(row.kg || 0)
  const count = picked === 'all' || !row ? Number(totalCount || 0) : Number(row.count || 0)
  return (
    <div className="col-span-2 adm-panel">
      <div className="flex items-center justify-between gap-2">
        <p className="adm-metric-label">{t('adm_stats_issued_kg')}</p>
        <select
          value={picked}
          onChange={(e) => setPicked(e.target.value)}
          aria-label={t('adm_stats_issued_kg')}
          className="max-w-[58%] rounded-lg px-2 py-1 text-[11px] font-semibold outline-none"
          style={{ background: 'var(--tg-bg)', color: 'var(--tg-text)', border: '1px solid var(--border)' }}
        >
          <option value="all">{t('adm_stats_issued_all')}</option>
          {(months || []).map((item) => (
            <option key={item.month} value={item.month}>{monthLabel(item.month, t)}</option>
          ))}
        </select>
      </div>
      <p className="adm-metric-num">{kg.toFixed(1)} кг</p>
      <p className="adm-metric-label">{count} {t('adm_stats_pcs')}</p>
    </div>
  )
}

function Pipeline({ rows, totalLabel }) {
  const total = rows.reduce((sum, row) => sum + row.count, 0)
  const max = Math.max(1, ...rows.map((row) => row.count))
  return (
    <div className="adm-panel">
      <p className="adm-metric-label">{totalLabel}</p>
      <p className="adm-metric-num">{total}</p>
      <div className="mt-4 flex flex-col gap-3">
        {rows.map((row) => (
          <div key={row.status}>
            <div className="flex items-baseline justify-between gap-3 mb-1.5">
              <span className="text-sm" style={{ color: 'var(--tg-text)' }}>{row.label}</span>
              <span className="text-sm font-semibold tabular-nums" style={{ color: 'var(--tg-text)' }}>{row.count}</span>
            </div>
            <div className="adm-track" data-status={row.status}><div style={{ width: `${Math.round((row.count / max) * 100)}%` }} /></div>
          </div>
        ))}
      </div>
    </div>
  )
}

function Stat({ label, value }) {
  return (
    <div className="adm-metric">
      <p className="adm-metric-label">{label}</p>
      <p className="adm-metric-num">{value ?? 0}</p>
    </div>
  )
}

function Mini({ label, value }) {
  return (
    <div>
      <p className="text-[10px]" style={{ color: 'var(--tg-hint)' }}>{label}</p>
      <p className="text-sm font-bold" style={{ color: 'var(--tg-text)' }}>{value}</p>
    </div>
  )
}
