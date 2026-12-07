import { useNavigate } from 'react-router-dom'
import { Bell } from 'lucide-react'
import useApi from '../hooks/useApi'
import { useT } from '../i18n/LanguageContext'
import { hapticTap } from '../lib/haptics'

export default function NotifyBell() {
  const navigate = useNavigate()
  const { t } = useT()
  const { data } = useApi('notifications/summary')
  const unread = Number(data?.unread || 0)
  const badge = unread > 9 ? '9+' : String(unread)

  return (
    <button
      type="button"
      className="notify-bell"
      aria-label={t('note_bell')}
      onClick={() => {
        hapticTap()
        navigate('/notifications')
      }}
    >
      <Bell size={22} strokeWidth={2.2} />
      {unread > 0 && <span className="notify-badge">{badge}</span>}
    </button>
  )
}
