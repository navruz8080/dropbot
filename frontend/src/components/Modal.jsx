import { useCallback, useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import useKeyboard from '../hooks/useKeyboard'
import useVisualViewportSize from '../hooks/useVisualViewportSize'
import { scrollInputIntoViewIfNeeded, scheduleScrollInputIntoView } from '../utils/scrollInputIntoView'
import { useT } from '../i18n/LanguageContext'
import { SAFE_BOTTOM } from '../lib/telegramSafeArea'

/**
 * Bottom-sheet: всегда снизу видимого экрана (портал в body).
 */
export default function Modal({ open, onClose, title, children, footer, noTabBar = false }) {
  const kbHeight = useKeyboard()
  const { height: vvH } = useVisualViewportSize()
  const scrollRef = useRef(null)

  const keyboardOpen = kbHeight > 12
  const overlayPadBottom = keyboardOpen || noTabBar
    ? '0px'
    : `calc(var(--bottom-tab-bar-height, 56px) + ${SAFE_BOTTOM})`

  const scrollFocusedIntoView = useCallback(() => {
    const root = scrollRef.current
    const t = document.activeElement
    if (!root?.contains(t) || !t?.matches?.('input, textarea, select')) return
    scrollInputIntoViewIfNeeded(t)
  }, [])

  useEffect(() => {
    if (!open) return
    const root = scrollRef.current
    if (!root) return
    const onFocusIn = (e) => {
      const t = e.target
      if (!t.matches?.('input, textarea, select')) return
      scheduleScrollInputIntoView(t)
    }
    root.addEventListener('focusin', onFocusIn)
    return () => root.removeEventListener('focusin', onFocusIn)
  }, [open])

  useEffect(() => {
    if (!open) return
    const vv = window.visualViewport
    let deb = null
    const onVV = () => {
      clearTimeout(deb)
      deb = setTimeout(() => {
        const t = document.activeElement
        if (scrollRef.current?.contains(t) && t?.matches?.('input, textarea, select')) {
          scrollInputIntoViewIfNeeded(t)
        }
      }, 120)
    }
    vv?.addEventListener('resize', onVV)
    vv?.addEventListener('scroll', onVV)
    return () => {
      clearTimeout(deb)
      vv?.removeEventListener('resize', onVV)
      vv?.removeEventListener('scroll', onVV)
    }
  }, [open])

  useEffect(() => {
    if (!open || !keyboardOpen) return
    scrollFocusedIntoView()
  }, [open, keyboardOpen, kbHeight, scrollFocusedIntoView])

  useEffect(() => {
    if (!open) return
    const b = document.body
    let scrollY = window.scrollY
    if (b.style.position === 'fixed' && b.style.top) {
      const locked = Math.abs(parseInt(b.style.top, 10))
      if (Number.isFinite(locked)) scrollY = locked
    }
    const prev = {
      overflow: b.style.overflow,
      position: b.style.position,
      top: b.style.top,
      width: b.style.width,
      left: b.style.left,
      right: b.style.right,
    }
    b.style.overflow = 'hidden'
    b.style.position = 'fixed'
    b.style.top = `-${scrollY}px`
    b.style.left = '0'
    b.style.right = '0'
    b.style.width = '100%'
    return () => {
      b.style.overflow = prev.overflow
      b.style.position = prev.position
      b.style.top = prev.top
      b.style.width = prev.width
      b.style.left = prev.left
      b.style.right = prev.right
      window.scrollTo(0, scrollY)
    }
  }, [open])

  if (!open || typeof document === 'undefined') return null

  const sheetMax = Math.max(220, Math.min(vvH * 0.88, (window.innerHeight || vvH) - 16))

  return createPortal(
    <div
      className="flex items-end justify-center"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 110,
        background: 'rgba(0,0,0,0.55)',
        overscrollBehavior: 'none',
        paddingBottom: overlayPadBottom,
        boxSizing: 'border-box',
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose?.()
      }}
    >
      <div
        className="bottom-sheet w-full max-w-lg rounded-t-2xl flex flex-col overflow-hidden animate-slide-up"
        style={{
          maxHeight: sheetMax,
          maxWidth: '100%',
          marginTop: 'auto',
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex-shrink-0 flex justify-center pt-3 pb-1">
          <div className="w-10 h-1 rounded-full" style={{ background: 'var(--border)' }} />
        </div>
        {title && (
          <div className="flex-shrink-0 px-5 pb-2">
            <p className="font-bold text-base" style={{ color: 'var(--tg-text)' }}>
              {title}
            </p>
          </div>
        )}

        <div
          ref={scrollRef}
          className="modal-scroll flex-1 min-h-0 overflow-y-auto px-5"
          style={{
            WebkitOverflowScrolling: 'touch',
            overscrollBehavior: 'contain',
            paddingBottom: footer ? 8 : 12,
          }}
        >
          {children}
        </div>

        {footer && (
          <div
            className="modal-footer flex-shrink-0 px-5 pt-3 border-t"
            style={{
              borderColor: 'var(--border)',
              background: 'var(--tg-bg)',
              paddingBottom: (!keyboardOpen && noTabBar)
                ? `max(12px, ${SAFE_BOTTOM})`
                : '12px',
            }}
          >
            {footer}
          </div>
        )}
      </div>
    </div>,
    document.body,
  )
}

export function ModalActions({
  onCancel,
  onConfirm,
  confirmLabel,
  loading = false,
  disabled = false,
  danger = false,
}) {
  const { t } = useT()
  const off = loading || disabled
  return (
    <div className="flex gap-2">
      <button
        type="button"
        onClick={onCancel}
        className="flex-1 py-3.5 rounded-xl text-sm font-semibold"
        style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
      >
        {t('cancel')}
      </button>
      <button
        type="button"
        onClick={onConfirm}
        disabled={off}
        className="flex-1 py-3.5 rounded-xl text-sm font-semibold text-white disabled:opacity-50"
        style={{ background: danger ? '#ef4444' : 'var(--brand-blue)' }}
      >
        {loading ? '...' : (confirmLabel || t('save'))}
      </button>
    </div>
  )
}
