import {
  Bell,
  Building2,
  Gift,
  MessageSquare,
  Package,
  Plane,
  ShieldAlert,
  ShoppingBag,
  Warehouse,
  Wrench,
} from 'lucide-react'
import { AIR_TONES } from '../lib/airTones'

const INK = AIR_TONES.home.ink

const MARKS = {
  iu_stock: { icon: Warehouse, color: AIR_TONES.packages.accent },
  transit: { icon: Plane, color: AIR_TONES.home.accent },
  at_pvz: { icon: Building2, color: AIR_TONES.profile.accent },
  ready: { icon: Package, color: AIR_TONES.packages.accent },
  reminder: { icon: Bell, color: AIR_TONES.bonuses.accent },
  problem: { icon: ShieldAlert, color: AIR_TONES.bonuses.accent },
  bonus: { icon: Gift, color: AIR_TONES.bonuses.accent },
  bonus_remind: { icon: Gift, color: AIR_TONES.bonuses.accent },
  bonus_expired: { icon: Gift, color: AIR_TONES.profile.accent },
  market_ok: { icon: ShoppingBag, color: AIR_TONES.home.accent },
  market_no: { icon: ShoppingBag, color: AIR_TONES.profile.accent },
  market_near: { icon: ShoppingBag, color: AIR_TONES.packages.accent },
  service: { icon: Wrench, color: AIR_TONES.profile.accent },
  review_reply: { icon: MessageSquare, color: AIR_TONES.home.accent },
}

export default function NoteMark({ kind, unread = false }) {
  const mark = MARKS[kind] || MARKS.ready
  const Icon = mark.icon
  return (
    <span className="note-mark" style={{ background: mark.color }} aria-hidden="true">
      <Icon size={18} strokeWidth={2.2} color={INK} />
      {unread ? <span className="note-dot" /> : null}
    </span>
  )
}

export function ParcelMark() {
  return (
    <span className="note-mark" style={{ background: AIR_TONES.packages.accent }} aria-hidden="true">
      <Package size={18} strokeWidth={2.2} color={INK} />
    </span>
  )
}
