import { useState } from 'react'
import useApi from '../hooks/useApi'
import api from '../lib/api'
import { useToast } from './ToastProvider'
import { useT } from '../i18n/LanguageContext'
import { doorTime, doorTone } from '../lib/pvzDoor'

const ACTIONS = [
  { presence: 'open', key: 'adm_door_open' },
  { presence: 'away', key: 'adm_door_away' },
  { presence: 'lunch', key: 'adm_door_lunch' },
  { presence: 'closed', key: 'adm_door_closed' },
]
const MINUTES = [15, 30, 45, 60]

function chipPresence(pick, door) {
  if (pick === 'away' || pick === 'lunch') return pick
  if (door.presence === 'lunch') return 'lunch'
  return 'away'
}

function nowLine(t, door, locale) {
  const time = doorTime(door.until, locale)
  return t(`adm_door_now_${door.presence}`, { time })
}

function DoorPanel({ door, busy, pick, onPick, onSave }) {
  const { t, dateLocale } = useT()
  const tone = doorTone(door.presence)
  const showChips = pick === 'away' || pick === 'lunch' || door.presence === 'away' || door.presence === 'lunch'

  return (
    <div
      className="rounded-2xl px-3 py-2.5 mb-2"
      style={{ background: tone.bg, border: `1px solid ${tone.border}` }}
    >
      <div className="flex items-center gap-2 min-w-0">
        <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: tone.fg }} />
        <p className="flex-1 min-w-0 text-[13px] font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
          {door.name} · {nowLine(t, door, dateLocale)}
        </p>
        {door.presence !== 'open' && (
          <button
            type="button"
            disabled={busy}
            onClick={() => onSave('open', null)}
            className="h-7 px-2.5 rounded-full text-[11px] font-bold text-white flex-shrink-0 disabled:opacity-50"
            style={{ background: '#059669' }}
          >
            {t('adm_door_back')}
          </button>
        )}
      </div>

      <div className="grid grid-cols-4 gap-1.5 mt-2">
        {ACTIONS.map(({ presence, key }) => {
          const on = door.presence === presence
          return (
            <button
              key={presence}
              type="button"
              disabled={busy}
              onClick={() => {
                if (presence === 'away') onPick('away')
                else if (presence === 'lunch') onSave('lunch', 60)
                else onSave(presence, null)
              }}
              className="h-8 rounded-lg text-[11px] font-semibold leading-tight disabled:opacity-50"
              style={on
                ? { background: tone.fg, color: '#fff' }
                : { background: 'var(--tg-bg)', color: 'var(--tg-text)', border: '1px solid var(--border)' }}
            >
              {t(key)}
            </button>
          )
        })}
      </div>

      {showChips && (
        <div className="flex gap-1.5 mt-1.5">
          {MINUTES.map((n) => (
            <button
              key={n}
              type="button"
              disabled={busy}
              onClick={() => onSave(chipPresence(pick, door), n)}
              className="flex-1 h-7 rounded-lg text-[11px] font-semibold disabled:opacity-50"
              style={{ background: 'var(--tg-bg)', color: 'var(--tg-text)', border: '1px solid var(--border)' }}
            >
              {t('adm_door_min', { n })}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

export default function AdminDoor() {
  const { toast } = useToast()
  const { data, reload } = useApi('admin/door')
  const [busyId, setBusyId] = useState(null)
  const [pick, setPick] = useState({})
  const doors = Array.isArray(data) ? data : []
  if (!doors.length) return null

  const save = async (door, presence, minutes) => {
    setBusyId(door.id)
    try {
      await api.patch(`admin/door/${door.id}`, { presence, minutes })
      setPick((prev) => ({ ...prev, [door.id]: presence === 'away' || presence === 'lunch' ? presence : null }))
      await reload()
    } catch (e) {
      toast(e.message || 'Error', { type: 'error' })
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="mb-2">
      {doors.map((door) => (
        <DoorPanel
          key={door.id}
          door={door}
          busy={busyId === door.id}
          pick={pick[door.id]}
          onPick={(presence) => setPick((prev) => ({ ...prev, [door.id]: presence }))}
          onSave={(presence, minutes) => save(door, presence, minutes)}
        />
      ))}
    </div>
  )
}
