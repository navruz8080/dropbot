import { useParams } from 'react-router-dom'
import useApi from '../hooks/useApi'
import { foodPhoto } from '../lib/foodPhoto'
import { useT } from '../i18n/LanguageContext'
import { useTheme } from '../components/ThemeProvider'
import { isAirTheme } from '../lib/theme'
import Loader from '../components/Loader'
import LabStagger from '../motion/LabStagger'

export default function FoodMenu() {
  const { venueId } = useParams()
  const { t, dateLocale } = useT()
  const { theme } = useTheme()
  const air = isAirTheme(theme)
  const { data, loading, error } = useApi(venueId ? `admin/food/venues/${venueId}` : null)

  if (loading && !data) return <Loader full />

  return (
    <div className="min-h-screen px-4 pt-3 pb-32" style={{ background: air ? 'transparent' : 'var(--tg-bg)' }}>
      {data?.sign_photo && (
        <img src={foodPhoto(data.sign_photo)} alt="" className="w-full h-40 object-cover rounded-2xl" />
      )}
      <p className="home-hello-text mt-3">{data?.name || t('svc_food')}</p>
      {error && <p className="text-sm mt-2" style={{ color: '#ef4444' }}>{error}</p>}
      {!data?.dishes?.length && (
        <p className="text-sm mt-3" style={{ color: 'var(--tg-hint)' }}>{t('adm_food_menu_empty')}</p>
      )}
      <LabStagger className={air ? 'air-menu mt-4' : 'flex flex-col gap-2 mt-4'} step={42}>
        {(data?.dishes || []).map((dish) => (
          <div
            key={dish.id}
            data-lab=""
            className={air ? 'air-menu-row' : 'card px-3 py-3 flex items-center gap-3'}
          >
            {dish.photo
              ? <img src={foodPhoto(dish.photo)} alt="" className="w-14 h-14 rounded-xl object-cover flex-shrink-0" />
              : <span className="w-14 h-14 rounded-xl flex-shrink-0" style={{ background: 'var(--tg-secondary-bg)' }} />}
            <span className="flex-1 min-w-0">
              <span className="block text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>{dish.name}</span>
              <span className="block text-xs mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                {Number(dish.price).toLocaleString(dateLocale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} {t('adm_cost_currency')}
              </span>
            </span>
          </div>
        ))}
      </LabStagger>
    </div>
  )
}
