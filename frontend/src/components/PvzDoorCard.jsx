import { MessageCircle } from 'lucide-react'
import { useT } from '../i18n/LanguageContext'
import { canWritePvz, doorSentence, doorTone, openPvzChat } from '../lib/pvzDoor'

export default function PvzDoorCard({ door, showWrite = true }) {
  const { t, dateLocale } = useT()
  if (!door?.presence) return null
  const tone = doorTone(door.presence)
  const line = t('door_strip', {
    pvz: door.name || t('profile_pvz'),
    status: doorSentence(t, door, dateLocale, true),
  })

  return (
    <div
      className="door-card rounded-2xl px-3 py-2 flex items-center gap-2"
      style={{ background: tone.bg, border: `1px solid ${tone.border}` }}
    >
      <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: tone.fg }} />
      <p className="flex-1 min-w-0 text-[13px] font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
        {line}
      </p>
      {showWrite && canWritePvz(door) && (
        <button
          type="button"
          onClick={() => openPvzChat(door)}
          className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center"
          style={{ background: tone.fg, color: '#fff' }}
          aria-label={t('door_write')}
        >
          <MessageCircle size={15} />
        </button>
      )}
    </div>
  )
}
