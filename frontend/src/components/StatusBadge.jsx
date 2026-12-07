import { useT } from '../i18n/LanguageContext'

const STATUS_STYLE = {
  AWAITING_IU:      { bg: '#7c3aed', color: '#fff' },
  IU_STOCK:         { bg: '#4f46e5', color: '#fff' },
  PENDING:          { bg: '#6b7280', color: '#fff' },
  IN_TRANSIT:       { bg: '#d97706', color: '#fff' },
  AT_PVZ:           { bg: '#1d4ed8', color: '#fff' },
  READY_FOR_PICKUP: { bg: '#059669', color: '#fff' },
  ISSUED:           { bg: '#374151', color: '#d1fae5' },
  CANCELED:         { bg: '#991b1b', color: '#fff' },
  IN_STOCK:         { bg: '#1d4ed8', color: '#fff' },
  PROBLEM:          { bg: '#b91c1c', color: '#fff' },
  OPEN:             { bg: '#059669', color: '#fff' },
  CLOSED:           { bg: '#6b7280', color: '#fff' },
}

export default function StatusBadge({ status, onClick }) {
  const { t } = useT()
  const s = STATUS_STYLE[status] ?? { bg: 'rgba(128,128,128,0.2)', color: 'var(--tg-hint)' }
  const label = status ? t(`st_${status}`) : '—'
  const body = (
    <span className="status-badge inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold whitespace-nowrap"
          data-status={status || ''}
          style={{ background: s.bg, color: s.color }}>
      {label === `st_${status}` ? (status || '—') : label}
    </span>
  )
  if (!onClick) return body
  return (
    <button
      type="button"
      onClick={(e) => { e.stopPropagation(); onClick(e) }}
      className="inline-flex"
    >
      {body}
    </button>
  )
}
