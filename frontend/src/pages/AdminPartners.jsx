import { Send } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import useApi from '../hooks/useApi'
import api from '../lib/api'
import { useT } from '../i18n/LanguageContext'

const KIND_KEY = {
  shop: 'profile_part_shop_t',
  blog: 'profile_part_blog_t',
  pvz: 'profile_part_pvz_t',
}

function openApplicant(row, draft) {
  const tg = window.Telegram?.WebApp
  const name = String(row.username || '').replace(/^@/, '').trim()
  const url = name
    ? `https://t.me/${name}?text=${encodeURIComponent(draft)}`
    : `tg://user?id=${row.user_id}`
  if (tg?.openTelegramLink && url.startsWith('https://')) {
    tg.openTelegramLink(url)
    return
  }
  window.open(url, '_blank')
}

export default function AdminPartners() {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { data, loading, error: loadErr, reload } = useApi('admin/partners', { status: 'new' })
  const rows = data || []

  const write = async (row, kind) => {
    openApplicant(row, t('adm_part_draft', { kind }))
    try {
      await api.patch(`admin/partners/${row.id}`, { status: 'done' })
      reload()
    } catch (_) {
      /* Чат уже открыт, заявка останется в списке, если статус не сохранился. */
    }
  }

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_partners')} subtitle={t('adm_part_sub')} />
        <div className="px-4 flex flex-col gap-3">
          {loadErr && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {loadErr}
            </div>
          )}
          {loading && <Loader />}
          {!loading && !rows.length && (
            <p className="text-sm text-center py-10" style={{ color: 'var(--tg-hint)' }}>{t('adm_svc_empty')}</p>
          )}

          {rows.map((row) => {
            const kind = t(KIND_KEY[row.kind] || 'profile_grid')
            const when = row.created_at
              ? new Date(row.created_at).toLocaleString(dateLocale, { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
              : ''
            const who = row.username ? `@${String(row.username).replace(/^@/, '')}` : ''
            return (
              <div
                key={row.id}
                className="rounded-2xl p-4"
                style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
              >
                <button type="button" onClick={() => navigate(`/admin/users/${row.user_id}`)} className="text-left min-w-0">
                  <p className="text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
                    {row.full_name || row.user_code || row.user_id}
                  </p>
                  <p className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>
                    {[who, row.user_code, row.phone, when].filter(Boolean).join(' · ')}
                  </p>
                </button>
                <p className="text-sm font-semibold mt-2" style={{ color: 'var(--tg-text)' }}>{kind}</p>
                <p className="text-sm mt-1 leading-relaxed" style={{ color: 'var(--tg-text)' }}>{row.message}</p>
                <button
                  type="button"
                  onClick={() => write(row, kind)}
                  className="mt-3 w-full py-2.5 rounded-xl text-sm font-semibold text-white flex items-center justify-center gap-2"
                  style={{ background: '#2AABEE' }}
                >
                  <Send size={15} />
                  {t('adm_part_write')}
                </button>
              </div>
            )
          })}
        </div>
      </div>
    </AdminGate>
  )
}
