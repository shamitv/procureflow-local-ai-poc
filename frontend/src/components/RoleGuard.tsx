import { Navigate } from 'react-router-dom'
import { useAuth } from '../store/AuthContext'
import { ROLE_HOME } from './Layout'
import type { ReactNode } from 'react'

export default function RoleGuard({ roles, children }: { roles: string[]; children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return null
  if (!user) return <Navigate to="/login" replace />
  if (!roles.includes(user.role)) {
    return <Navigate to={ROLE_HOME[user.role] ?? '/dashboard'} replace />
  }
  return <>{children}</>
}
