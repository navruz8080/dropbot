import { useCallback, useContext, useEffect, useMemo, useState, createContext } from 'react'
import {
  applyTheme,
  chooseTheme,
  followsSystem,
  readStoredTheme,
  subscribeSystemTheme,
  systemFreshTheme,
} from '../lib/theme'

const ThemeContext = createContext(null)

export function ThemeProvider({ children }) {
  const [theme, setThemeState] = useState(readStoredTheme)
  const [locked, setLocked] = useState(() => !followsSystem())

  useEffect(() => {
    if (locked) return undefined
    return subscribeSystemTheme((next) => setThemeState(applyTheme(next)))
  }, [locked])


  const setTheme = useCallback((id) => {
    setLocked(true)
    setThemeState(chooseTheme(id))
  }, [])

  const value = useMemo(() => ({ theme, setTheme }), [theme, setTheme])

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (ctx) return ctx
  return { theme: systemFreshTheme(), setTheme: () => {} }
}
