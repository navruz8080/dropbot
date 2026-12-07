import { useNavigate } from 'react-router-dom'
import useApi from '../hooks/useApi'
import PageHeader from '../components/PageHeader'
import { SkeletonList } from '../components/Skeleton'
import { useT } from '../i18n/LanguageContext'
import { hapticTap } from '../lib/haptics'
import { noteCopy } from '../lib/notes'
import NoteMark from '../components/NoteMark'
import LabStagger from '../motion/LabStagger'

function when(iso, locale) {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString(locale, {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Asia/Dushanbe',
  })
}

export default function Notifications() {
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { data, loading, error } = useApi('notifications')
  const items = data?.items || []

  return (
    <div className="min-h-screen pb-28" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('note_list')} />
      {loading && !items.length ? (
        <div className="px-4"><SkeletonList rows={4} /></div>
      ) : null}
      {!loading && error && !items.length ? (
        <div className="px-4">
          <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{error}</p>
        </div>
      ) : null}
      {!loading && !error && !items.length ? (
        <LabStagger className="px-4">
          <div data-lab="" className="card p-4">
            <p className="text-sm leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{t('note_empty')}</p>
          </div>
        </LabStagger>
      ) : null}
      <LabStagger className="px-4 flex flex-col gap-2" step={40}>
        {items.map((item) => {
          const copy = noteCopy(t, item)
          return (
            <button
              key={item.id}
              type="button"
              data-lab=""
              className="card note-row"
              onClick={() => {
                hapticTap()
                navigate(`/notifications/${item.id}`, { state: { item } })
              }}
            >
              <NoteMark kind={item.kind} unread={!item.read_at} />
              <span className="note-copy">
                <span className="note-title">{copy.title}</span>
                <span className="note-body">{copy.body}</span>
                <span className="note-time">{when(item.created_at, dateLocale)}</span>
              </span>
            </button>
          )
        })}
      </LabStagger>
    </div>
  )
}
