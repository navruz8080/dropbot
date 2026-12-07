import { useEffect } from 'react'
import { applySafeInsets, subscribeSafeTop } from '../lib/telegramSafeArea'

/** Держит --app-safe-top / --app-safe-bottom при смене fullscreen и inset'ов. */
export default function useTelegramSafeArea() {
  useEffect(() => subscribeSafeTop(applySafeInsets), [])
}
