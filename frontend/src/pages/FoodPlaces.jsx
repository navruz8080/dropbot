import { useNavigate } from 'react-router-dom'
import useApi from '../hooks/useApi'
import { foodPhoto } from '../lib/foodPhoto'
import { useT } from '../i18n/LanguageContext'
import { useTheme } from '../components/ThemeProvider'
import { isAirTheme } from '../lib/theme'
import { hapticSelect } from '../lib/haptics'
import Loader from '../components/Loader'
import ServiceSoon from './ServiceSoon'
import LabStagger from '../motion/LabStagger'

export default function FoodPlaces() {
  const navigate = useNavigate()
  const { t } = useT()
  const { theme } = useTheme()
  const air = isAirTheme(theme)
  const { data: profile } = useApi('user/profile')
  const { data, loading, error } = useApi(profile?.is_admin ? 'admin/food/venues' : null)
  const venues = Array.isArray(data) ? data : []

  if (profile && !profile.is_admin) return <ServiceSoon titleKey="svc_food" />
  if (loading && !venues.length) return <Loader full />

  return (
    <div className="min-h-screen px-4 pt-3 pb-32" style={{ background: air ? 'transparent' : 'var(--tg-bg)' }}>
      <p className="home-hello-text">{t('svc_food')}</p>
      {error && (
        <p className="text-sm mt-3" style={{ color: '#ef4444' }}>{error}</p>
      )}
      {!loading && !venues.length && (
        <p className="text-sm mt-3" style={{ color: 'var(--tg-hint)' }}>{t('adm_food_empty')}</p>
      )}
      <LabStagger className="flex flex-col gap-3 mt-4" step={48}>
        {venues.map((venue) => (
          <button
            key={venue.id}
            type="button"
            data-lab=""
            onClick={() => { hapticSelect(); navigate(`/food/${venue.id}`) }}
            className="rounded-2xl overflow-hidden text-left"
            style={{ background: 'var(--card-bg)', border: '1px solid var(--border)' }}
          >
            {venue.sign_photo
              ? <img src={foodPhoto(venue.sign_photo)} alt="" className="w-full h-36 object-cover" />
              : <div className="w-full h-24" style={{ background: 'var(--tg-secondary-bg)' }} />}
            <p className="px-4 py-3 text-base font-bold" style={{ color: 'var(--tg-text)' }}>{venue.name}</p>
          </button>
        ))}
      </LabStagger>
    </div>
  )
}
