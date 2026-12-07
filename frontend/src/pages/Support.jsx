import { MessageCircle, ChevronDown, ChevronUp, Shield } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import { useT } from '../i18n/LanguageContext'
import LabStagger from '../motion/LabStagger'

const FAQ_KEYS = [7, 1, 2, 3, 4, 5, 6]
const STATUS_ITEMS = [
  ['guide_wait_t', 'guide_wait_d'],
  ['guide_got_t', 'guide_got_d'],
  ['guide_go_t', 'guide_go_d'],
  ['guide_sort_t', 'guide_sort_d'],
  ['guide_ready_t', 'guide_ready_d'],
]

function FaqItem({ q, a, anchor, startOpen }) {
  const [open, setOpen] = useState(startOpen)
  useEffect(() => {
    if (startOpen) setOpen(true)
  }, [startOpen])
  useEffect(() => {
    if (!startOpen || !anchor) return
    const node = document.getElementById(anchor)
    if (node) node.scrollIntoView({ block: 'start', behavior: 'smooth' })
  }, [startOpen, anchor])
  return (
    <div id={anchor || undefined} className={`theme-border ${open ? '' : 'border-b last:border-b-0'}`}>
      <button onClick={() => setOpen(o => !o)}
        className="w-full flex items-center justify-between px-4 py-3.5 text-left">
        <span className="text-sm font-medium pr-3" style={{ color: 'var(--tg-text)' }}>{q}</span>
        {open
          ? <ChevronUp size={16} style={{ color: 'var(--tg-hint)', flexShrink: 0 }} />
          : <ChevronDown size={16} style={{ color: 'var(--tg-hint)', flexShrink: 0 }} />
        }
      </button>
      {open && (
        a
          ? <p className="px-4 pb-3.5 text-sm whitespace-pre-line" style={{ color: 'var(--tg-hint)' }}>{a}</p>
          : null
      )}
      {!open && <div className="theme-divider h-px mx-4" />}
    </div>
  )
}

export default function Support() {
  const { t } = useT()
  const navigate = useNavigate()
  const { hash } = useLocation()
  const openStatus = hash === '#statuses'

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('support_title')} />

      <LabStagger className="px-4 flex flex-col gap-4" step={48}>
        <button data-lab="" onClick={() => window.Telegram?.WebApp?.openTelegramLink?.('https://t.me/droptj_support')}
          className="card w-full flex items-center gap-3 px-4 py-3 text-left active:opacity-80">
          <span
            className="air-ico w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0"
            style={{ background: 'var(--brand-blue)' }}
          >
            <MessageCircle size={20} color="var(--tg-btn-text)" />
          </span>
          <span className="text-left min-w-0">
            <span className="block font-bold" style={{ color: 'var(--tg-text)' }}>{t('support_write')}</span>
            <span className="block text-sm mt-0.5" style={{ color: 'var(--tg-hint)' }}>{t('support_reply')}</span>
          </span>
        </button>

        <div>
          <p className="section-title mb-2 px-1">{t('support_faq')}</p>
          <div className="card overflow-hidden air-split">
            <div data-lab="" className="air-row border-b theme-border">
              <StatusFaq open={openStatus} />
            </div>
            {FAQ_KEYS.map((n, i) => (
              <div key={n} data-lab="" className={`air-row ${i < FAQ_KEYS.length - 1 ? 'border-b theme-border' : ''}`}>
                <FaqItem q={t(`faq_q${n}`)} a={t(`faq_a${n}`)} />
              </div>
            ))}
          </div>
        </div>

        <button
          type="button"
          data-lab=""
          onClick={() => navigate('/privacy')}
          className="card p-4 flex items-center gap-3 text-left w-full active:opacity-75"
        >
          <span
            className="air-ico w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
            style={{ background: 'var(--brand-blue)' }}
          >
            <Shield size={18} color="var(--tg-btn-text)" />
          </span>
          <span className="text-sm font-medium" style={{ color: 'var(--tg-text)' }}>
            {t('privacy_title')}
          </span>
        </button>
      </LabStagger>
    </div>
  )
}

function StatusFaq({ open: startOpen }) {
  const { t } = useT()
  const [open, setOpen] = useState(startOpen)
  useEffect(() => {
    if (startOpen) setOpen(true)
  }, [startOpen])
  useEffect(() => {
    if (!startOpen) return
    const node = document.getElementById('statuses')
    if (node) node.scrollIntoView({ block: 'start', behavior: 'smooth' })
  }, [startOpen])
  return (
    <div id="statuses" className="theme-border">
      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center justify-between px-4 py-3.5 text-left"
      >
        <span className="text-sm font-medium pr-3" style={{ color: 'var(--tg-text)' }}>{t('guide_title')}</span>
        {open
          ? <ChevronUp size={16} style={{ color: 'var(--tg-hint)', flexShrink: 0 }} />
          : <ChevronDown size={16} style={{ color: 'var(--tg-hint)', flexShrink: 0 }} />
        }
      </button>
      {open && (
        <LabStagger className="px-4 pb-4 flex flex-col gap-3" step={40}>
          {STATUS_ITEMS.map(([title, body]) => (
            <div key={title} data-lab="">
              <p className="text-sm font-bold" style={{ color: 'var(--tg-text)' }}>{t(title)}</p>
              <p className="text-sm mt-1 leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{t(body)}</p>
            </div>
          ))}
        </LabStagger>
      )}
      {!open && <div className="theme-divider h-px mx-4" />}
    </div>
  )
}
