import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import useApi from '../hooks/useApi'
import Loader from './Loader'

export default function AdminGate({ children }) {
  const navigate = useNavigate()
  const { data: profile, loading } = useApi('user/profile')

  useEffect(() => {
    if (!loading && profile && !profile.is_admin) navigate('/', { replace: true })
  }, [loading, profile, navigate])

  if (loading || !profile?.is_admin) return <Loader full />
  return (
    <div style={{ paddingBottom: 'var(--app-safe-bottom, 0px)' }}>
      {children}
    </div>
  )
}
