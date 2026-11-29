import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api } from '../lib/api'
import type { User } from '../types'

interface AuthState {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  logout: () => void
  hasRole: (...roles: string[]) => boolean
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    async function restore() {
      // The session lives in an httpOnly cookie — JS cannot read it, so the only way to
      // know whether we are logged in is asking /auth/me and letting the backend decide.
      try {
        const me = await api.get<User>('/api/v1/auth/me')
        if (!cancelled) setUser(me)
      } catch {
        if (!cancelled) setUser(null)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    restore()
    return () => { cancelled = true }
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    // Backend sets the httpOnly session cookie on this response; no token handling in JS
    const data = await api.post<{ access_token: string; user: User }>('/api/v1/auth/login', { email, password })
    setUser(data.user)
    return data.user
  }, [])

  const logout = useCallback(() => {
    // Best-effort server-side cookie clear; local state always drops regardless
    void api.post('/api/v1/auth/logout').catch(() => {})
    setUser(null)
  }, [])

  const hasRole = useCallback((...roles: string[]) => !!user && roles.includes(user.role), [user])

  const value = useMemo(() => ({ user, loading, login, logout, hasRole }), [user, loading, login, logout, hasRole])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
