import { useEffect, useRef } from 'react'
import { useT } from '../i18n/LanguageContext'

function Wall() {
  return (
    <svg className="boot-art" viewBox="0 0 160 100" aria-hidden="true">
      <path
        fill="#3A3450"
        d="M0 100V74h14v-8h10v8h10v-8h10v8h12V58h10v-8h18v8h10v16h10v-8h10v8h16V54h10v-10h18v10h12V72h10V100H0z"
      />
      <path fill="#C9C2D8" d="M96 42h40l8-12H88l8 12z" />
      <rect x="106" y="42" width="20" height="22" rx="2" fill="#C9C2D8" />
      <rect x="112" y="48" width="8" height="10" rx="2" fill="#16131C" />
    </svg>
  )
}

function Bayterek() {
  return (
    <svg className="boot-art" viewBox="0 0 160 100" aria-hidden="true">
      <ellipse cx="80" cy="90" rx="36" ry="5" fill="#4A4360" />
      <path
        d="M46 88C50 62 64 48 76 44"
        fill="none"
        stroke="#C9C2D8"
        strokeWidth="7"
        strokeLinecap="round"
      />
      <path
        d="M114 88C110 62 96 48 84 44"
        fill="none"
        stroke="#C9C2D8"
        strokeWidth="7"
        strokeLinecap="round"
      />
      <rect x="68" y="40" width="24" height="5" rx="2" fill="#C9C2D8" />
      <circle cx="80" cy="24" r="15" fill="#FFB020" />
      <circle cx="80" cy="24" r="6.5" fill="#16131C" />
      <circle cx="80" cy="24" r="2.5" fill="#D6FF4A" />
    </svg>
  )
}

function Registan() {
  return (
    <svg className="boot-art" viewBox="0 0 160 100" aria-hidden="true">
      <rect x="28" y="46" width="104" height="46" rx="4" fill="#2A2438" />
      <rect x="22" y="28" width="16" height="64" rx="3" fill="#4A4360" />
      <rect x="122" y="28" width="16" height="64" rx="3" fill="#4A4360" />
      <path fill="#8B7CFF" d="M52 48c0-22 56-22 56 0H52z" />
      <circle cx="80" cy="18" r="3" fill="#D6FF4A" />
      <path fill="#100D16" d="M58 92V64c0-14 44-14 44 0v28H58z" />
    </svg>
  )
}

function Pamir() {
  return (
    <svg className="boot-art" viewBox="0 0 160 100" aria-hidden="true">
      <path fill="#3A3450" d="M8 92L38 48l22 22 24-46 20 34 28-18 20 52H8z" />
      <path fill="#F6F3FB" d="M76 32l8-8 8 12-6 2-4-4z" />
      <rect x="46" y="58" width="12" height="34" rx="2" fill="#6E6588" />
      <rect x="102" y="58" width="12" height="34" rx="2" fill="#6E6588" />
      <rect x="54" y="66" width="52" height="26" rx="3" fill="#2A2438" />
      <path fill="#100D16" d="M68 92V78c0-8 24-8 24 0v14H68z" />
    </svg>
  )
}

const MARKS = [
  { key: 'boot_cn', Art: Wall },
  { key: 'boot_kz', Art: Bayterek },
  { key: 'boot_uz', Art: Registan },
  { key: 'boot_tj', Art: Pamir },
]

function Truck({ truckRef }) {
  return (
    <div className="boot-truck" ref={truckRef}>
      <svg viewBox="0 0 140 72" aria-hidden="true">
        <rect x="2" y="36" width="88" height="20" rx="8" fill="#D6FF4A" />
        <rect x="8" y="28" width="72" height="14" rx="5" fill="#16131C" />
        <rect x="12" y="16" width="18" height="22" rx="4" fill="#FFB020" />
        <path d="M12 26h18" stroke="#16131C" strokeWidth="1.6" />
        <rect x="32" y="12" width="18" height="26" rx="4" fill="#FF4F8B" />
        <path d="M32 24h18" stroke="#16131C" strokeWidth="1.6" />
        <rect x="52" y="18" width="18" height="20" rx="4" fill="#8B7CFF" />
        <path d="M52 27h18" stroke="#16131C" strokeWidth="1.6" />
        <path fill="#D6FF4A" d="M78 28h36a12 12 0 0 1 12 12v8a8 8 0 0 1-8 8H78V28z" />
        <rect x="98" y="34" width="18" height="11" rx="3" fill="#16131C" />
        <circle cx="124" cy="46" r="2.2" fill="#16131C" />
      </svg>
      <i className="boot-wheel boot-wheel-back" />
      <i className="boot-wheel boot-wheel-front" />
    </div>
  )
}

function Heavens() {
  return (
    <div className="boot-heavens">
      <svg className="boot-phase boot-sun" viewBox="0 0 32 32" aria-hidden="true">
        <circle cx="16" cy="16" r="6" fill="#FFB020" />
        <g stroke="#FFB020" strokeWidth="2" strokeLinecap="round">
          <path d="M16 3v4M16 25v4M3 16h4M25 16h4M6.8 6.8l2.8 2.8M22.4 22.4l2.8 2.8M25.2 6.8l-2.8 2.8M9.6 22.4l-2.8 2.8" />
        </g>
      </svg>
      <svg className="boot-phase boot-clouds" viewBox="0 0 44 32" aria-hidden="true">
        <ellipse cx="16" cy="20" rx="9" ry="6" fill="#A79FB4" />
        <ellipse cx="28" cy="19" rx="10" ry="7" fill="#C9C2D8" />
        <ellipse cx="22" cy="15" rx="8" ry="6" fill="#F6F3FB" />
      </svg>
      <svg className="boot-phase boot-moon" viewBox="0 0 32 32" aria-hidden="true">
        <path fill="#F6F3FB" d="M20 6a10 10 0 1 0 6 18 8 8 0 1 1-6-18z" />
      </svg>
      <svg className="boot-phase boot-stars" viewBox="0 0 44 32" aria-hidden="true">
        <circle cx="8" cy="10" r="1.5" fill="#F6F3FB" />
        <circle cx="22" cy="6" r="1.7" fill="#D6FF4A" />
        <circle cx="36" cy="12" r="1.4" fill="#F6F3FB" />
        <circle cx="14" cy="22" r="1.2" fill="#8B7CFF" />
        <circle cx="30" cy="20" r="1.5" fill="#F6F3FB" />
      </svg>
    </div>
  )
}

export default function BootRoute() {
  const { t } = useT()
  const skyRef = useRef(null)
  const truckRef = useRef(null)

  useEffect(() => {
    const sky = skyRef.current
    const truck = truckRef.current
    if (!sky || !truck) return undefined
    let frame = 0
    const tick = () => {
      const truckBox = truck.getBoundingClientRect()
      const tx = truckBox.left + truckBox.width / 2
      sky.querySelectorAll('.boot-mark').forEach((mark) => {
        const box = mark.getBoundingClientRect()
        const mid = box.left + box.width / 2
        mark.classList.toggle('is-lit', Math.abs(tx - mid) < box.width * 0.32)
      })
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [])

  return (
    <div className="boot-stage" aria-hidden="true">
      <Heavens />
      <div className="boot-sky" ref={skyRef}>
        <div className="boot-strip">
          {MARKS.map((mark) => (
            <div className="boot-mark" key={mark.key}>
              <mark.Art />
              <span>{t(mark.key)}</span>
            </div>
          ))}
        </div>
      </div>
      <span className="boot-gust boot-gust-a" />
      <span className="boot-gust boot-gust-b" />
      <span className="boot-gust boot-gust-c" />
      <Truck truckRef={truckRef} />
      <div className="boot-ground" />
      <div className="boot-lane" />
    </div>
  )
}
