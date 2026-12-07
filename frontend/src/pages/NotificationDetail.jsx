import { useEffect } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import useApi from '../hooks/useApi'
import api from '../lib/api'
import PageHeader from '../components/PageHeader'
import { SkeletonBox } from '../components/Skeleton'
import NoteMark, { ParcelMark } from '../components/NoteMark'
import { useT } from '../i18n/LanguageContext'
import { hapticTap } from '../lib/haptics'
import { isTrackNote, noteCopy, noteDest } from '../lib/notes'
import LabStagger from '../motion/LabStagger'

function day(iso, locale) {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleDateString(locale, {
    day: 'numeric',
    month: 'short',
    timeZone: 'Asia/Dushanbe',
  })
}

function kgLabel(weight, t, locale) {
  const number = Number(weight)
  if (!Number.isFinite(number) || number <= 0) return ''
  const text = number.toLocaleString(locale, { maximumFractionDigits: 2 })
  return t('home_bonus_kg', { n: text })
}

export default function NotificationDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const { t, dateLocale } = useT()
  const seeded = location.state?.item
  const { data, loading } = useApi(seeded ? null : `notifications/${id}`)
  const item = seeded || data

  useEffect(() => {
    if (!id) return undefined
    api.post(`notifications/${id}/read`).catch(() => {})
    return undefined
  }, [id])

  if (!item && loading) {
    return (
      <div className="min-h-screen px-4 pt-4" style={{ background: 'var(--tg-bg)' }}>
        <SkeletonBox className="h-24 rounded-3xl" />
      </div>
    )
  }

  if (!item) {
    return (
      <div className="min-h-screen" style={{ background: 'var(--tg-bg)' }}>
        <PageHeader title={t('note_list')} />
        <div className="px-4">
          <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('note_missing')}</p>
        </div>
      </div>
    )
  }

  const copy = noteCopy(t, item)
  const tracks = item.payload?.tracks || []
  const dest = noteDest(item)

  const openDest = () => {
    if (!dest) return
    hapticTap()
    navigate(dest.path, dest.state ? { state: dest.state } : undefined)
  }

  return (
    <div className="min-h-screen pb-28" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={copy.title} />
      <LabStagger className="px-4" step={42}>
        <div data-lab="" className="card p-4 flex items-start gap-3">
          <NoteMark kind={item.kind} />
          <p className="text-[15px] leading-relaxed" style={{ color: 'var(--tg-text)' }}>{copy.body}</p>
        </div>
        {isTrackNote(item.kind) && tracks.length > 0 && (
          <div className="mt-3">
            <p className="text-xs font-semibold mb-2" style={{ color: 'var(--tg-hint)' }}>{t('note_tracks')}</p>
            <div className="card overflow-hidden">
              {tracks.map((track, index) => {
                const name = String(track.name || track.label || '').trim()
                const statusKey = track.status ? `st_${track.status}` : ''
                const status = statusKey && t(statusKey) !== statusKey ? t(statusKey) : ''
                const weight = kgLabel(track.weight, t, dateLocale)
                const accepted = track.accepted_at ? day(track.accepted_at, dateLocale) : ''
                const extra = [status, weight, track.pvz].filter(Boolean).join(' · ')
                return (
                  <button
                    key={track.id || track.track}
                    type="button"
                    data-lab=""
                    className="note-track"
                    style={index < tracks.length - 1 ? { borderBottom: '1px solid var(--border)' } : undefined}
                    onClick={() => {
                      hapticTap()
                      navigate(`/packages/${track.id}`)
                    }}
                  >
                    <ParcelMark />
                    <span className="note-copy">
                      <span className="note-title">{name || track.track}</span>
                      {name ? <span className="note-time">{track.track}</span> : null}
                      {accepted ? (
                        <span className="note-meta">{t('note_accepted', { date: accepted })}</span>
                      ) : null}
                      {extra ? <span className="note-meta">{extra}</span> : null}
                    </span>
                    <ChevronRight size={18} style={{ color: 'var(--tg-hint)', flexShrink: 0, marginTop: 2 }} />
                  </button>
                )
              })}
            </div>
          </div>
        )}
        {dest && (
          <button type="button" data-lab="" className="note-go" onClick={openDest}>
            {t('note_go')}
          </button>
        )}
      </LabStagger>
    </div>
  )
}
