import { useEffect } from 'react'
import useKeyboard from '../hooks/useKeyboard'

/**
 * Пробрасывает высоту клавиатуры в CSS --keyboard-inset для scroll-margin у полей ввода на всех экранах.
 */
export default function KeyboardInsetProvider({ children }) {
  const kb = useKeyboard()
  useEffect(() => {
    const v = kb > 0 ? `${Math.round(kb)}px` : '0px'
    document.documentElement.style.setProperty('--keyboard-inset', v)
    return () => {
      document.documentElement.style.removeProperty('--keyboard-inset')
    }
  }, [kb])
  return children
}
