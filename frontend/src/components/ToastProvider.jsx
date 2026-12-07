import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { CheckCircle2, CircleAlert } from 'lucide-react'
import { hapticError, hapticSuccess } from '../lib/haptics'
import { SAFE_BOTTOM } from '../lib/telegramSafeArea'

const ToastContext = createContext(null)
const DURATION_MS = 2600

/**
 * Короткое сообщение внизу экрана вместо модального showAlert:
 * не требует закрытия и не прерывает то, что человек делает.
 */
export function ToastProvider({ children }) {
  const [toast, setToast] = useState(null)
  const timer = useRef(null)

  const hide = useCallback(() => {
    clearTimeout(timer.current)
    setToast(null)
  }, [])

  const show = useCallback((text, { type = 'success' } = {}) => {
    if (!text) return
    clearTimeout(timer.current)
    setToast({ text: String(text), type, id: Date.now() })
    if (type === 'error') hapticError()
    else hapticSuccess()
    timer.current = setTimeout(() => setToast(null), DURATION_MS)
  }, [])

  useEffect(() => () => clearTimeout(timer.current), [])

  const value = useMemo(() => ({ toast: show, hideToast: hide }), [show, hide])

  return (
    <ToastContext.Provider value={value}>
      {children}
      {toast && typeof document !== 'undefined' && createPortal(
        <div
          className="fixed left-0 right-0 flex justify-center px-4 pointer-events-none"
          style={{
            bottom: `calc(var(--bottom-tab-bar-height, 56px) + ${SAFE_BOTTOM} + 12px)`,
            zIndex: 120,
          }}
        >
          <button
            key={toast.id}
            type="button"
            onClick={hide}
            className="pointer-events-auto animate-toast-in max-w-sm w-full flex items-center gap-2.5 rounded-2xl px-4 py-3 text-left shadow-lg"
            style={{
              background: toast.type === 'error' ? '#ef4444' : '#111827',
              color: '#fff',
            }}
          >
            {toast.type === 'error'
              ? <CircleAlert size={18} className="flex-shrink-0" />
              : <CheckCircle2 size={18} className="flex-shrink-0" />}
            <span className="text-sm font-medium leading-snug">{toast.text}</span>
          </button>
        </div>,
        document.body,
      )}
    </ToastContext.Provider>
  )
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (ctx) return ctx
  /* Вне провайдера (тесты, отдельный рендер) — не роняем экран. */
  return { toast: () => {}, hideToast: () => {} }
}
