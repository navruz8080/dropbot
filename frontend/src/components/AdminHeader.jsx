import { useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'

export default function AdminHeader({ title, subtitle, back = '/admin', action }) {
  const navigate = useNavigate()
  return (
    <div className="flex items-center gap-3 px-4 pt-4 pb-4">
      <button
        type="button"
        onClick={() => {
          const idx = window.history.state?.idx
          if (typeof idx === 'number' && idx > 0) navigate(-1)
          else navigate(back)
        }}
        className="icon-btn w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0"
        aria-label="back"
      >
        <ArrowLeft size={20} style={{ color: 'var(--tg-text)' }} />
      </button>
      <div className="min-w-0 flex-1">
        <h1 className="text-xl font-bold truncate" style={{ color: 'var(--tg-text)' }}>{title}</h1>
        {subtitle && (
          <p className="text-xs truncate" style={{ color: 'var(--tg-hint)' }}>{subtitle}</p>
        )}
      </div>
      {action}
    </div>
  )
}
