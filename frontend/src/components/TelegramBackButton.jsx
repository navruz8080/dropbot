import { useEffect } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

function parentPath(pathname) {
  if (!pathname || pathname === '/') return '/'
  if (pathname === '/admin') return '/'
  if (pathname.startsWith('/admin/users/')) return '/admin/users'
  if (pathname.startsWith('/admin/boxes/')) return '/admin/boxes'
  if (pathname.startsWith('/admin/pvz/')) return '/admin/pvz'
  if (pathname.startsWith('/admin/')) return '/admin'
  if (pathname.startsWith('/packages/')) return '/packages'
  if (/^\/market\/\d+\/edit/.test(pathname)) return pathname.replace(/\/edit$/, '')
  if (pathname.startsWith('/market/seller/')) return '/market'
  if (pathname.startsWith('/market/')) return '/market'
  const parts = pathname.replace(/\/+$/, '').split('/').filter(Boolean)
  if (parts.length <= 1) return '/'
  return `/${parts.slice(0, -1).join('/')}`
}

export default function TelegramBackButton() {
  const { pathname } = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    const bb = window.Telegram?.WebApp?.BackButton
    if (!bb) return

    if (pathname === '/' || pathname.startsWith('/register')) {
      bb.hide()
      return
    }

    const onBack = () => {
      const idx = window.history.state?.idx
      if (typeof idx === 'number' && idx > 0) {
        navigate(-1)
        return
      }
      navigate(parentPath(pathname))
    }

    bb.onClick(onBack)
    bb.show()
    return () => {
      bb.offClick?.(onBack)
    }
  }, [pathname, navigate])

  useEffect(() => () => {
    window.Telegram?.WebApp?.BackButton?.hide()
  }, [])

  return null
}
