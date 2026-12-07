import {
  Ban, AlertTriangle, Pill, Flame, Bug,
  Cigarette, Banknote, Lock, FlaskConical, Wine,
  Syringe, BookX, EyeOff, Plane,
  BatteryCharging, Droplets, Apple, Info, Venus,
} from 'lucide-react'
import PageHeader from '../components/PageHeader'
import { useT } from '../i18n/LanguageContext'
import LabStagger from '../motion/LabStagger'

/* Запрет — по Таможенному кодексу РТ, законам об оружии, наркотиках и табаке,
   УК РТ (контрабанда, порнография, поддельные лекарства). Ограничения —
   правила карго: таможня может пропустить, склад в Китае — нет. */
const BANNED = [
  { icon: Ban,           color: '#ef4444', n: 1 },
  { icon: Pill,          color: '#8b5cf6', n: 2 },
  { icon: AlertTriangle, color: '#f59e0b', n: 3 },
  { icon: Flame,         color: '#ef4444', n: 4 },
  { icon: FlaskConical,  color: '#7c3aed', n: 5 },
  { icon: Cigarette,     color: '#6b7280', n: 6 },
  { icon: Wine,          color: '#b45309', n: 7 },
  { icon: Banknote,      color: '#d97706', n: 8 },
  { icon: Lock,          color: '#3b82f6', n: 9 },
  { icon: Syringe,       color: '#dc2626', n: 10 },
  { icon: Bug,           color: '#059669', n: 11 },
  { icon: BookX,         color: '#7c3aed', n: 12 },
  { icon: Venus,         color: '#db2777', n: 18 },
  { icon: EyeOff,        color: '#0f766e', n: 13 },
  { icon: Plane,         color: '#1d4ed8', n: 14 },
]

const LIMITED = [
  { icon: BatteryCharging, color: '#0ea5e9', n: 15 },
  { icon: Droplets,        color: '#0284c7', n: 16 },
  { icon: Apple,           color: '#16a34a', n: 17 },
]

function ItemRow({ icon: Icon, color, n, last, t }) {
  return (
    <div data-lab="" className={`air-row flex items-center gap-3 px-4 py-3.5 ${last ? '' : 'theme-border border-b'}`}>
      <div
        className="proh-ico w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{ background: `${color}1a` }}
      >
        <Icon size={20} color={color} />
      </div>
      <div className="min-w-0">
        <p className="text-sm font-medium" style={{ color: 'var(--tg-text)' }}>{t(`proh_${n}`)}</p>
        <p className="text-xs mt-0.5 leading-snug" style={{ color: 'var(--tg-hint)' }}>{t(`proh_${n}d`)}</p>
      </div>
    </div>
  )
}

export default function Prohibited() {
  const { t } = useT()

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('proh_title')} subtitle={t('proh_sub')} />

      <div className="px-4 mb-4">
        <div
          className="rounded-2xl p-4 flex items-start gap-3"
          style={{ background: '#ef444415', border: '1px solid #ef444430' }}
        >
          <AlertTriangle size={20} color="#ef4444" className="flex-shrink-0 mt-0.5" />
          <p className="text-sm leading-snug" style={{ color: 'var(--tg-text)' }}>
            {t('proh_warn')}
          </p>
        </div>
      </div>

      <LabStagger className="px-4 flex flex-col gap-4" step={42}>
        <div>
          <p className="section-title px-1 mb-2">{t('proh_ban')}</p>
          <div className="card overflow-hidden air-split">
            {BANNED.map((item, i) => (
              <ItemRow key={item.n} {...item} last={i === BANNED.length - 1} t={t} />
            ))}
          </div>
        </div>

        <div>
          <p className="section-title px-1 mb-2">{t('proh_lim')}</p>
          <div className="card overflow-hidden air-split">
            {LIMITED.map((item, i) => (
              <ItemRow key={item.n} {...item} last={i === LIMITED.length - 1} t={t} />
            ))}
          </div>
        </div>

        <div
          data-lab=""
          className="flex items-start gap-2.5 rounded-xl p-3 mb-2"
          style={{ background: 'var(--tg-secondary-bg)' }}
        >
          <Info size={16} style={{ color: 'var(--tg-hint)' }} className="flex-shrink-0 mt-0.5" />
          <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
            {t('proh_hint')}
          </p>
        </div>
      </LabStagger>
    </div>
  )
}
