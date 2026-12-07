import { useNavigate } from 'react-router-dom'
import { Package as PackageIcon, ShieldCheck } from 'lucide-react'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import useApi from '../hooks/useApi'
import api, { mediaUrl } from '../lib/api'
import { formatPrice } from '../lib/market'
import { useT } from '../i18n/LanguageContext'

export default function AdminMarket() {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { data: queue, loading, error, reload } = useApi('market/moderation')
  const rows = queue || []

  const handleApprove = async (id) => {
    await api.post(`market/${id}/approve`)
    reload()
  }
  const handleReject = async (id) => {
    const reason = window.prompt(t('mkt_reject_reason')) ?? ''
    await api.post(`market/${id}/reject`, { reason })
    reload()
  }

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_market')} subtitle={t('adm_mkt_sub')} />
        <div className="px-4 flex flex-col gap-3">
          {loading && <Loader />}
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error}</div>
          )}
          {!loading && !rows.length && (
            <div className="text-center py-16">
              <ShieldCheck size={40} className="mx-auto mb-3" style={{ color: 'var(--tg-hint)' }} />
              <p style={{ color: 'var(--tg-hint)' }}>{t('mkt_queue_empty')}</p>
            </div>
          )}
          {rows.map((item) => (
            <div key={item.id} className="rounded-2xl p-3 flex gap-3"
                 style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}>
              <div className="w-20 h-20 rounded-xl overflow-hidden flex-shrink-0 flex items-center justify-center"
                   style={{ background: 'var(--tg-bg)' }}>
                {item.photos?.[0]
                  ? <img src={mediaUrl(item.photos[0])} alt="" className="w-full h-full object-cover" />
                  : <PackageIcon size={24} style={{ color: 'var(--tg-hint)' }} />}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold line-clamp-1" style={{ color: 'var(--tg-text)' }}>{item.title}</p>
                <p className="text-sm font-bold" style={{ color: 'var(--brand-blue)' }}>
                  {formatPrice(item.price, item.currency, t, dateLocale)}
                </p>
                {item.description && (
                  <p className="text-xs line-clamp-2 mt-0.5" style={{ color: 'var(--tg-hint)' }}>{item.description}</p>
                )}
                <p className="text-[11px] mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                  {item.seller_name || t('mkt_seller')} · {item.contact || '—'}
                </p>
                <div className="flex gap-2 mt-2">
                  <button type="button" onClick={() => navigate(`/market/${item.id}`)}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold"
                    style={{ background: 'var(--tg-bg)', color: 'var(--tg-text)' }}>
                    {t('mkt_open')}
                  </button>
                  <button type="button" onClick={() => handleApprove(item.id)}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold text-white" style={{ background: '#10b981' }}>
                    {t('mkt_approve')}
                  </button>
                  <button type="button" onClick={() => handleReject(item.id)}
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold text-white" style={{ background: '#ef4444' }}>
                    {t('mkt_reject')}
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </AdminGate>
  )
}
