import { useNavigate } from 'react-router-dom'
import useApi from '../hooks/useApi'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import { useT } from '../i18n/LanguageContext'

export default function AdminReferrals() {
  const { t, dateLocale } = useT()
  const navigate = useNavigate()
  const { data, loading, error } = useApi('admin/referrals')

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_refs')} subtitle={t('adm_refs_sub')} />
        <div className="px-4 flex flex-col gap-3">
          {loading && <Loader />}
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error}</div>
          )}
          {data && (
            <>
              <div className="grid grid-cols-3 gap-2">
                <Mini label={t('adm_stats_referrers')} value={data.referrers} />
                <Mini label={t('adm_stats_invited')} value={data.invited} />
                <Mini label={t('adm_stats_bonus')} value={`${Number(data.bonus_kg || 0).toFixed(1)} кг`} />
              </div>

              <p className="section-title mt-2">{t('adm_refs_top')}</p>
              {(data.top || []).map((u, i) => (
                <button
                  key={u.user_id}
                  type="button"
                  onClick={() => navigate(`/admin/users/${u.user_id}`)}
                  className="text-left rounded-xl px-3 py-2.5"
                  style={{ background: 'var(--tg-secondary-bg)' }}
                >
                  <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
                    {i + 1}. {u.user_code ? `${u.user_code} · ` : ''}{u.full_name || u.user_id}
                  </p>
                  <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                    {t('adm_refs_invited_n', { n: u.invited })} · {Number(u.bonus_kg || 0).toFixed(2)} кг
                  </p>
                </button>
              ))}

              <p className="section-title mt-2">{t('adm_refs_recent')}</p>
              {(data.recent || []).map((r) => (
                <div
                  key={`${r.referrer_id}-${r.invited_id}`}
                  className="rounded-xl px-3 py-2.5"
                  style={{ background: 'var(--tg-secondary-bg)' }}
                >
                  <p className="text-sm" style={{ color: 'var(--tg-text)' }}>
                    <button type="button" onClick={() => navigate(`/admin/users/${r.referrer_id}`)} className="font-semibold">
                      {r.referrer_code || r.referrer_name || r.referrer_id}
                    </button>
                    {' → '}
                    <button type="button" onClick={() => navigate(`/admin/users/${r.invited_id}`)}>
                      {r.invited_code || r.invited_name || r.invited_id}
                    </button>
                  </p>
                  <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                    {Number(r.bonus_kg || 0).toFixed(2)} кг
                    {r.last_bonus_at
                      ? ` · ${new Date(r.last_bonus_at).toLocaleDateString(dateLocale)}`
                      : ''}
                  </p>
                </div>
              ))}
            </>
          )}
        </div>
      </div>
    </AdminGate>
  )
}

function Mini({ label, value }) {
  return (
    <div className="rounded-xl px-2 py-3 text-center" style={{ background: 'var(--tg-secondary-bg)' }}>
      <p className="text-lg font-bold" style={{ color: 'var(--tg-text)' }}>{value}</p>
      <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>{label}</p>
    </div>
  )
}
