import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import api from '../lib/api'
import { DATE_LOCALE, translations } from './translations'

const STORAGE_KEY = 'drop_lang'
const LanguageContext = createContext(null)

function readStoredLang() {
  try {
    const s = localStorage.getItem(STORAGE_KEY)
    if (s === 'ru' || s === 'tj' || s === 'uz') return s
  } catch {
    /* ignore */
  }
  return 'ru'
}

export function LanguageProvider({ children }) {
  const [lang, setLangState] = useState(readStoredLang)
  const userPicked = useRef(false)

  useEffect(() => {
    document.documentElement.lang = lang === 'tj' ? 'tg' : lang
    try {
      localStorage.setItem(STORAGE_KEY, lang)
    } catch {
      /* ignore */
    }
  }, [lang])

  useEffect(() => {
    let cancelled = false
    api
      .get('user/profile')
      .then((u) => {
        if (cancelled || userPicked.current) return
        let code = u?.language
        if (code === 'tg') code = 'tj'
        if (code === 'ru' || code === 'tj' || code === 'uz') {
          setLangState(code)
        }
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [])

  const setLang = useCallback(async (code) => {
    if (code !== 'ru' && code !== 'tj' && code !== 'uz') return
    userPicked.current = true
    setLangState(code)
    try {
      localStorage.setItem(STORAGE_KEY, code)
    } catch {
      /* ignore */
    }
    try {
      await api.patch('user/profile', { language: code })
    } catch {
      /* UI already switched */
    }
  }, [])

  const t = useCallback(
    (key, vars) => {
      const dict = translations[lang] || translations.ru
      let s = dict[key] ?? translations.ru[key] ?? key
      if (vars) {
        for (const [k, v] of Object.entries(vars)) {
          s = s.split(`{${k}}`).join(String(v ?? ''))
        }
      }
      return s
    },
    [lang]
  )

  const dateLocale = DATE_LOCALE[lang] || 'ru-RU'

  const value = useMemo(
    () => ({ lang, setLang, t, dateLocale }),
    [lang, setLang, t, dateLocale]
  )

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useT() {
  const ctx = useContext(LanguageContext)
  if (!ctx) {
    const t = (key) => translations.ru[key] ?? key
    return { lang: 'ru', setLang: async () => {}, t, dateLocale: 'ru-RU' }
  }
  return ctx
}
