import { useState } from 'react'
import { avatarUrl } from '../lib/api'
import { faceTraits } from '../lib/faceAvatar'

function Hair({ style, color }) {
  if (style === 0) {
    return <path d="M8 18c0-10 8-16 16-16s16 6 16 16v4H8v-4z" fill={color} />
  }
  if (style === 1) {
    return (
      <>
        <path d="M10 22c2-14 10-18 22-14 4 2 6 8 6 14v2H10v-2z" fill={color} />
        <path d="M6 20l4-10 2 6M38 18l-4-8-3 7" stroke={color} strokeWidth="3" strokeLinecap="round" fill="none" />
      </>
    )
  }
  if (style === 2) {
    return <rect x="10" y="6" width="28" height="16" rx="3" fill={color} />
  }
  if (style === 3) {
    return (
      <>
        <ellipse cx="24" cy="14" rx="16" ry="12" fill={color} />
        <path d="M8 18v8h4v-6M36 18v8h-4v-6" fill={color} />
      </>
    )
  }
  if (style === 4) {
    return <path d="M12 8h24l2 14H10l2-14z" fill={color} />
  }
  return (
    <>
      <circle cx="24" cy="12" r="11" fill={color} />
      <rect x="13" y="12" width="22" height="12" fill={color} />
    </>
  )
}

function Eyes({ kind, accent }) {
  if (kind === 0) {
    return (
      <>
        <circle cx="18" cy="28" r="2.2" fill="#16131C" />
        <circle cx="30" cy="28" r="2.2" fill="#16131C" />
      </>
    )
  }
  if (kind === 1) {
    return (
      <>
        <rect x="15" y="26" width="5" height="4" rx="1" fill="#16131C" />
        <rect x="28" y="26" width="5" height="4" rx="1" fill="#16131C" />
      </>
    )
  }
  if (kind === 2) {
    return (
      <>
        <circle cx="18" cy="28" r="3" fill="#fff" />
        <circle cx="30" cy="28" r="3" fill="#fff" />
        <circle cx="18" cy="28" r="1.5" fill="#16131C" />
        <circle cx="30" cy="28" r="1.5" fill="#16131C" />
      </>
    )
  }
  if (kind === 3) {
    return (
      <>
        <path d="M14 28h7M27 28h7" stroke="#16131C" strokeWidth="2.2" strokeLinecap="round" />
        <circle cx="17.5" cy="28" r="1.2" fill={accent} />
        <circle cx="30.5" cy="28" r="1.2" fill={accent} />
      </>
    )
  }
  return (
    <>
      <path d="M15 29c2-3 5-3 7 0M26 29c2-3 5-3 7 0" stroke="#16131C" strokeWidth="2" fill="none" strokeLinecap="round" />
    </>
  )
}

function Mouth({ kind }) {
  if (kind === 0) return <path d="M20 36h8" stroke="#16131C" strokeWidth="2" strokeLinecap="round" />
  if (kind === 1) return <path d="M19 35c2 3 8 3 10 0" stroke="#16131C" strokeWidth="2" fill="none" strokeLinecap="round" />
  if (kind === 2) return <rect x="20" y="34" width="8" height="3" rx="1" fill="#16131C" />
  return <path d="M20 37c3-3 7-3 8 0" stroke="#16131C" strokeWidth="2" fill="none" strokeLinecap="round" />
}

function FaceSvg({ faceId, title }) {
  const t = faceTraits(faceId)
  return (
    <svg viewBox="0 0 48 48" width="100%" height="100%" aria-hidden={title ? undefined : true} role={title ? 'img' : 'presentation'}>
      {title ? <title>{title}</title> : null}
      <circle cx="24" cy="24" r="24" fill={t.bg} />
      <Hair style={t.hairStyle} color={t.hair} />
      <ellipse cx="24" cy="30" rx="13" ry="14" fill={t.skin} />
      <Eyes kind={t.eyes} accent={t.accent} />
      <Mouth kind={t.mouth} />
      {t.glasses && (
        <>
          <rect x="12" y="24" width="10" height="8" rx="2" fill="none" stroke="#16131C" strokeWidth="1.8" />
          <rect x="26" y="24" width="10" height="8" rx="2" fill="none" stroke="#16131C" strokeWidth="1.8" />
          <path d="M22 28h4" stroke="#16131C" strokeWidth="1.8" />
        </>
      )}
      {t.pierce && <circle cx="35" cy="34" r="1.4" fill={t.accent} />}
      {t.mole && <circle cx="29" cy="33" r="1" fill="#16131C" opacity="0.55" />}
      {/* Лёгкий «пиксельный» контур лица */}
      <ellipse cx="24" cy="30" rx="13" ry="14" fill="none" stroke="rgba(22,19,28,0.12)" strokeWidth="1" />
    </svg>
  )
}

/**
 * Круг аватара: своё фото или лицо из face_id.
 * Подписи не нужны — просто картинка.
 */
export default function FaceMark({
  faceId = 0,
  photo = null,
  size = 40,
  className = '',
  onClick,
  disabled = false,
}) {
  const [photoBroken, setPhotoBroken] = useState(false)
  const style = {
    width: size,
    height: size,
    borderRadius: '50%',
    overflow: 'hidden',
    flexShrink: 0,
    display: 'block',
    padding: 0,
    border: 0,
    background: 'var(--tg-secondary-bg)',
  }

  const showPhoto = Boolean(photo) && !photoBroken
  const inner = showPhoto ? (
    <img
      src={avatarUrl(photo)}
      alt=""
      onError={() => setPhotoBroken(true)}
      style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
    />
  ) : (
    <FaceSvg faceId={faceId} />
  )

  if (onClick) {
    return (
      <button
        type="button"
        className={className}
        style={{ ...style, padding: 0, border: 0, cursor: disabled ? 'default' : 'pointer' }}
        onClick={onClick}
        disabled={disabled}
        aria-label=" "
      >
        {inner}
      </button>
    )
  }

  return (
    <span className={className} style={style} aria-hidden="true">
      {inner}
    </span>
  )
}
