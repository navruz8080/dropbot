import { useState, useEffect, useCallback, useRef } from 'react'
import api from '../lib/api'
import { cacheKeyOf, getCached, hasCached, setCached } from '../lib/apiCache'

/** Не дёргаем сервер чаще, чем раз в 10 с, когда апп просто вернулся на передний план. */
const REVALIDATE_MIN_GAP_MS = 10_000
/** Курсы Эсхаты меняются днём. WebView Telegram часто не шлёт visibilitychange. */
const LIVE_ENDPOINTS = new Set(['rates', 'home'])
const LIVE_POLL_MS = 3 * 60 * 1000

export default function useApi(endpoint, params) {
  /* Ключ вместо объекта: иначе новый литерал params на каждый рендер зациклит эффект. */
  const paramsKey = JSON.stringify(params ?? null)
  const cacheKey = endpoint ? cacheKeyOf(endpoint, paramsKey) : null

  /* Читаем кеш в инициализаторе: эффекты идут после отрисовки, иначе успел бы мигнуть скелетон. */
  const [data, setData] = useState(() => (cacheKey ? getCached(cacheKey) ?? null : null))
  const [loading, setLoading] = useState(() => (cacheKey ? !hasCached(cacheKey) : false))
  const [error, setError] = useState(null)
  const [refreshing, setRefreshing] = useState(false)

  const lastLoadAt = useRef(0)
  const hasData = useRef(cacheKey ? hasCached(cacheKey) : false)
  /* Ответ на устаревший запрос (сменили вкладку) не должен затирать свежие данные. */
  const reqId = useRef(0)

  /* silent: показываем прежние данные и не роняем экран в ошибку — для обновления в фоне. */
  const run = useCallback(async ({ silent = false } = {}) => {
    if (!endpoint) { setLoading(false); setData(null); return }
    const id = ++reqId.current
    if (silent) setRefreshing(true)
    else { setLoading(true); setError(null) }
    lastLoadAt.current = Date.now()
    try {
      const res = await api.get(endpoint, { params: JSON.parse(paramsKey) ?? undefined })
      if (id !== reqId.current) return
      setCached(cacheKeyOf(endpoint, paramsKey), res)
      setData(res)
      hasData.current = true
      setError(null)
    } catch (e) {
      if (id !== reqId.current) return
      if (!silent || !hasData.current) setError(e.message)
    } finally {
      if (id === reqId.current) {
        setLoading(false)
        setRefreshing(false)
      }
    }
  }, [endpoint, paramsKey])

  useEffect(() => {
    if (cacheKey && hasCached(cacheKey)) {
      /* Данные уже на экране — обновляем их, не показывая загрузку. */
      hasData.current = true
      setData(getCached(cacheKey))
      setError(null)
      setLoading(false)
      run({ silent: true })
      return
    }
    hasData.current = false
    run()
  }, [run, cacheKey])

  /* Статус посылки и курс: подтягиваем, когда апп снова открыли.
     У курсов ещё таймер: мини-апп Telegram часто остаётся в памяти и не прячет вкладку. */
  useEffect(() => {
    if (!endpoint) return undefined
    const refresh = () => {
      if (Date.now() - lastLoadAt.current < REVALIDATE_MIN_GAP_MS) return
      run({ silent: true })
    }
    const onVisible = () => {
      if (document.visibilityState !== 'visible') return
      refresh()
    }
    document.addEventListener('visibilitychange', onVisible)
    window.addEventListener('focus', refresh)
    window.addEventListener('pageshow', refresh)
    const tg = window.Telegram?.WebApp
    tg?.onEvent?.('activated', refresh)
    const timer = LIVE_ENDPOINTS.has(endpoint)
      ? window.setInterval(refresh, LIVE_POLL_MS)
      : 0
    return () => {
      document.removeEventListener('visibilitychange', onVisible)
      window.removeEventListener('focus', refresh)
      window.removeEventListener('pageshow', refresh)
      tg?.offEvent?.('activated', refresh)
      if (timer) window.clearInterval(timer)
    }
  }, [run, endpoint])

  const reload = useCallback(() => run({ silent: hasData.current }), [run])
  const retry = useCallback(() => run(), [run])

  return { data, loading, error, refreshing, reload, retry }
}
