import { useNavigate } from 'react-router-dom'
import {
  ScanLine, Search, Box, MapPin, BarChart3, Download, Gift, Receipt, UtensilsCrossed,
  Wrench, Megaphone, ShoppingBag, Handshake, Star,
} from 'lucide-react'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import AdminDoor from '../components/AdminDoor'
import useApi from '../hooks/useApi'
import { useT } from '../i18n/LanguageContext'
import LabStagger from '../motion/LabStagger'

const GROUPS = [
  {
    id: 'floor',
    title: 'adm_group_floor',
    items: [
      { icon: ScanLine, key: 'adm_hub_intake', path: '/admin/packages', wide: true },
      { icon: Box, key: 'adm_hub_boxes', path: '/admin/boxes' },
      { icon: Receipt, key: 'adm_hub_shipments', path: '/admin/shipments' },
      { icon: MapPin, key: 'adm_hub_pvz', path: '/admin/pvz' },
    ],
  },
  {
    id: 'people',
    title: 'adm_group_people',
    items: [
      { icon: Search, key: 'adm_hub_clients', path: '/admin/users' },
      { icon: Wrench, key: 'adm_hub_services', path: '/admin/services', badge: 'services_new' },
      { icon: Handshake, key: 'adm_hub_partners', path: '/admin/partners', badge: 'partners_new' },
      { icon: Star, key: 'adm_hub_reviews', path: '/admin/reviews', badge: 'reviews_pending' },
    ],
  },
  {
    id: 'shop',
    title: 'adm_group_shop',
    items: [
      { icon: ShoppingBag, key: 'adm_hub_market', path: '/admin/market', badge: 'market_pending' },
      { icon: UtensilsCrossed, key: 'adm_hub_food', path: '/admin/food' },
      { icon: Megaphone, key: 'adm_hub_broadcast', path: '/admin/broadcast' },
    ],
  },
  {
    id: 'office',
    title: 'adm_group_office',
    items: [
      { icon: BarChart3, key: 'adm_hub_stats', path: '/admin/stats' },
      { icon: Gift, key: 'adm_hub_refs', path: '/admin/referrals' },
      { icon: Download, key: 'adm_hub_exports', path: '/admin/exports' },
    ],
  },
]

export default function AdminHome() {
  const navigate = useNavigate()
  const { t } = useT()
  const { data: inbox } = useApi('admin/inbox')

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('tile_admin')} subtitle={t('adm_hub_sub')} back="/" />

        <div className="px-4 pb-4">
          <AdminDoor />
          {GROUPS.map((group) => (
            <section key={group.id}>
              <p className="adm-section">{t(group.title)}</p>
              <LabStagger className="grid grid-cols-2 gap-2.5" replay={group.id} step={42} shift={18}>
                {group.items.map(({ icon: Icon, key, path, badge, wide }) => {
                  const n = badge && inbox ? Number(inbox[badge] || 0) : 0
                  return (
                    <button
                      key={path}
                      type="button"
                      data-lab=""
                      onClick={() => navigate(path)}
                      className={`adm-tile${wide ? ' col-span-2' : ''}`}
                    >
                      <span className="adm-tile-ico" aria-hidden="true">
                        <Icon size={18} strokeWidth={2} />
                      </span>
                      <span className="adm-tile-title">{t(key)}</span>
                      {n > 0 && <span className="adm-tile-count">{n > 99 ? '99+' : n}</span>}
                    </button>
                  )
                })}
              </LabStagger>
            </section>
          ))}
          <p className="adm-note">{t('adm_hub_hint')}</p>
        </div>
      </div>
    </AdminGate>
  )
}
