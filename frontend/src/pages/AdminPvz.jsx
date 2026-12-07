import { useNavigate } from 'react-router-dom'
import { Inbox, ScanLine, UserCheck, Package } from 'lucide-react'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import useAdminPvz from '../hooks/useAdminPvz'
import { useT } from '../i18n/LanguageContext'

const TILES = [
  { icon: Inbox,     key: 'adm_pvz_accept', path: '/admin/pvz/accept',   color: '#0ea5e9' },
  { icon: ScanLine,  key: 'adm_pvz_sort',   path: '/admin/pvz/sort',     color: '#d97706' },
  { icon: UserCheck, key: 'adm_pvz_issue',  path: '/admin/pvz/issue',    color: '#10b981' },
  { icon: Package,   key: 'adm_pvz_list',   path: '/admin/pvz/packages', color: '#6B3FE7' },
]

export default function AdminPvz() {
  const navigate = useNavigate()
  const { t } = useT()
  const { pvzId, pvz, list, loading, select } = useAdminPvz()

  if (loading) return <Loader full />

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_pvz')} subtitle={t('adm_pvz_sub')} />

        <div className="px-4">
          <p className="section-title mb-2">{t('adm_pvz_pick')}</p>
          <div className="flex flex-col gap-1.5 mb-5">
            {list.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => select(p.id)}
                className="text-left rounded-xl px-3 py-2.5"
                style={pvzId === p.id
                  ? { background: 'var(--brand-blue)', color: '#fff' }
                  : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
              >
                <p className="text-sm font-semibold">{p.code_prefix || p.name}</p>
                <p className="text-[11px] opacity-70">{p.name}</p>
              </button>
            ))}
          </div>

          {pvz && (
            <div className="grid grid-cols-2 gap-3">
              {TILES.map(({ icon: Icon, key, path, color }) => (
                <button
                  key={path}
                  type="button"
                  onClick={() => navigate(path)}
                  className="rounded-2xl p-4 text-left active:scale-[0.98] transition-transform"
                  style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
                >
                  <div
                    className="w-11 h-11 rounded-xl flex items-center justify-center mb-3"
                    style={{ background: color + '18' }}
                  >
                    <Icon size={22} color={color} strokeWidth={2} />
                  </div>
                  <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>{t(key)}</p>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </AdminGate>
  )
}
