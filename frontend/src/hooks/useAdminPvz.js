import { useCallback, useEffect, useState } from 'react'
import useApi from './useApi'

const KEY = 'drop_admin_pvz_id'

export default function useAdminPvz() {
  const { data: list, loading } = useApi('admin/pvz')
  const [pvzId, setPvzId] = useState(() => {
    try {
      const v = localStorage.getItem(KEY)
      return v ? Number(v) : null
    } catch {
      return null
    }
  })

  const items = list || []

  useEffect(() => {
    if (pvzId || !items.length) return
    if (items.length === 1) {
      setPvzId(items[0].id)
      try { localStorage.setItem(KEY, String(items[0].id)) } catch (_) {}
    }
  }, [items, pvzId])

  const select = useCallback((id) => {
    setPvzId(id)
    try { localStorage.setItem(KEY, String(id)) } catch (_) {}
  }, [])

  const pvz = items.find((p) => p.id === pvzId) || null
  return { pvzId, pvz, list: items, loading, select }
}
