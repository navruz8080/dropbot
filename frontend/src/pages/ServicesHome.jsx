import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CalendarCheck, Grid3x3, Hammer, LayoutGrid, List, Megaphone, Package, ShoppingBasket, UtensilsCrossed } from 'lucide-react'
import useApi from '../hooks/useApi'
import { useT } from '../i18n/LanguageContext'
import { useTheme } from '../components/ThemeProvider'
import { hapticSelect } from '../lib/haptics'
import { AIR_TONES } from '../lib/airTones'
import { isAirTheme, isAtelierTheme, isNightTheme } from '../lib/theme'
import { AtelierIndex, AtelierLayoutSwitch } from './AtelierHome'
import { NightIndex, NightLayoutSwitch, NightWhen } from './NightHome'
import { readMenuLayout, saveMenuLayout } from '../lib/menuLayout'
import LabStagger from '../motion/LabStagger'

const SERVICES = [
  { path: '/china', icon: Package, title: 'svc_china', hint: 'svc_china_hint', color: AIR_TONES.packages.accent },
  { path: '/market', icon: Megaphone, title: 'svc_ads', hint: 'svc_ads_hint', color: AIR_TONES.home.accent },
  { path: '/food', icon: UtensilsCrossed, title: 'svc_food', hint: 'svc_food_hint', color: AIR_TONES.bonuses.accent },
  { path: '/bring', icon: ShoppingBasket, title: 'svc_bring', hint: 'svc_bring_hint', color: AIR_TONES.profile.accent },
  { path: '/book', icon: CalendarCheck, title: 'svc_book', hint: 'svc_book_hint', color: AIR_TONES.home.accent },
  { path: '/master', icon: Hammer, title: 'svc_master', hint: 'svc_master_hint', color: AIR_TONES.bonuses.accent },
]

function Bead({ icon: Icon, color, large = false }) {
  return (
    <span className={large ? 'air-bead air-bead-lg' : 'air-bead'} style={{ background: color }} aria-hidden="true">
      <Icon size={large ? 28 : 18} strokeWidth={2.2} color={AIR_TONES.home.ink} />
    </span>
  )
}

export default function ServicesHome() {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { theme } = useTheme()
  const { data: user } = useApi('user/profile')
  const [menuLayout, setMenuLayout] = useState(readMenuLayout)
  const air = isAirTheme(theme)
  const name = (user?.full_name || '').trim().split(/\s+/)[0]
  const open = (path) => { hapticSelect(); navigate(path) }
  const setLayout = (id) => setMenuLayout(saveMenuLayout(id))

  if (isNightTheme(theme)) {
    return (
      <div className="night-screen">
        <header className="night-head">
          <div>
            <NightWhen locale={dateLocale} place={user?.pvz_address || user?.pvz_name} />
            <h1>{name ? `${t('home_hello')}, ${name}` : t('svc_pick')}</h1>
          </div>
        </header>
        <div className="night-menu-head">
          <p className="night-section">{t('svc_pick')}</p>
          <NightLayoutSwitch
            layout={menuLayout === 'grid' ? 'grid' : 'cards'}
            onChange={setLayout}
            t={t}
          />
        </div>
        <NightIndex
          cols={menuLayout === 'grid' ? 3 : 1}
          items={SERVICES.map((item, index) => ({
            key: item.path,
            title: t(item.title),
            hint: t(item.hint),
            icon: item.icon,
            color: ['#f5c451', '#3dd68c', '#6aa7ff', '#f072b6', '#b79bff', '#f0a05a'][index],
            onClick: () => open(item.path),
          }))}
        />
      </div>
    )
  }

  if (isAtelierTheme(theme)) {
    return (
      <div className="atelier-screen">
        <header className="atelier-head">
          <h1>{name || t('svc_pick')}</h1>
        </header>
        <div className="atelier-menu-head">
          <p className="atelier-lead">{t('svc_pick')}</p>
          <AtelierLayoutSwitch
            layout={menuLayout === 'grid' ? 'grid' : 'cards'}
            onChange={setLayout}
            t={t}
          />
        </div>
        <AtelierIndex
          cols={menuLayout === 'grid' ? 3 : 2}
          items={SERVICES.map((item, index) => ({
            key: item.path,
            title: t(item.title),
            hint: t(item.hint),
            icon: item.icon,
            color: ['#C4552A', '#1F6B5A', '#C43B5A', '#2F5D9A', '#C4892A', '#5C4D8A'][index],
            onClick: () => open(item.path),
          }))}
        />
      </div>
    )
  }

  return (
    <div className="min-h-screen px-4 pt-3 pb-32" style={{ background: air ? 'transparent' : 'var(--tg-bg)' }}>
      <div className="home-hello">
        <p className="home-hello-text">{name ? `${t('home_hello')}, ${name}` : t('home_hello')}</p>
      </div>

      {air && (
        <div className="air-menu-head">
          <p className="air-block-title">{t('svc_pick')}</p>
          <div className="air-view" role="group" aria-label={t('svc_pick')}>
            {[
              { id: 'list', icon: List, key: 'home_menu_list' },
              { id: 'cards', icon: LayoutGrid, key: 'home_menu_cards' },
              { id: 'grid', icon: Grid3x3, key: 'home_menu_grid' },
            ].map(({ id, icon: Icon, key }) => (
              <button
                key={id}
                type="button"
                aria-label={t(key)}
                className={menuLayout === id ? 'on' : ''}
                onClick={() => { if (menuLayout !== id) { hapticSelect(); setLayout(id) } }}
              >
                <Icon size={15} strokeWidth={menuLayout === id ? 2.4 : 1.8} />
              </button>
            ))}
          </div>
        </div>
      )}

      {!air && <p className="section-title mt-4">{t('svc_pick')}</p>}

      {(!air || menuLayout === 'list') && (
        <LabStagger className={air ? 'air-menu' : 'flex flex-col gap-2'} replay={menuLayout}>
          {SERVICES.map((item) => {
            const Icon = item.icon
            return (
            <button
              key={item.path}
              type="button"
              data-lab=""
              className={air ? 'air-menu-row' : 'card px-3 py-3 flex items-center gap-3 text-left'}
              onClick={() => open(item.path)}
            >
              {air
                ? <Bead icon={Icon} color={item.color} />
                : (
                  <span className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0" style={{ background: `${item.color}18` }}>
                    <Icon size={20} color={item.color} strokeWidth={2} />
                  </span>
                )}
              <span className="min-w-0">
                <span className="block">{t(item.title)}</span>
                {!air && <span className="block text-[11px] font-medium mt-0.5" style={{ color: 'var(--tg-hint)' }}>{t(item.hint)}</span>}
              </span>
            </button>
            )
          })}
        </LabStagger>
      )}

      {air && menuLayout === 'cards' && (
        <LabStagger className="air-menu-cards" replay={menuLayout}>
          {SERVICES.map((item) => (
            <button key={item.path} type="button" data-lab="" className="air-menu-card" onClick={() => open(item.path)}>
              <Bead icon={item.icon} color={item.color} />
              <span>{t(item.title)}</span>
            </button>
          ))}
        </LabStagger>
      )}

      {air && menuLayout === 'grid' && (
        <LabStagger className="air-menu-grid" replay={menuLayout}>
          {SERVICES.map((item) => (
            <button key={item.path} type="button" data-lab="" className="air-menu-cell" onClick={() => open(item.path)}>
              <Bead icon={item.icon} color={item.color} large />
              <span>{t(item.title)}</span>
            </button>
          ))}
        </LabStagger>
      )}
    </div>
  )
}
