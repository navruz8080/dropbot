import { useNavigate } from 'react-router-dom'
import { MapPin } from 'lucide-react'

export default function PvzBar({ pvz, onChange }) {
  const navigate = useNavigate()
  if (!pvz) return null
  return (
    <button
      type="button"
      onClick={() => (onChange ? onChange() : navigate('/admin/pvz'))}
      className="icon-btn mx-4 mb-3 w-[calc(100%-2rem)] rounded-xl px-3 py-2 flex items-center gap-2 text-left"
    >
      <MapPin size={14} style={{ color: 'var(--brand-green)' }} />
      <span className="text-xs font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
        {pvz.code_prefix || pvz.name}{pvz.name && pvz.code_prefix ? ` · ${pvz.name}` : ''}
      </span>
    </button>
  )
}
