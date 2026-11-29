import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../store/AuthContext'
import Button from '../components/ui/Button'
import ErrorBanner from '../components/ui/ErrorBanner'
import { ROLE_HOME } from '../components/Layout'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!email.trim() || !password) {
      setError('Enter your email and password')
      return
    }
    setSubmitting(true)
    setError(null)
    try {
      const user = await login(email.trim(), password)
      navigate(ROLE_HOME[user.role] ?? '/dashboard', { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="login-shell">
      <div className="login-card card card-pad">
        <div className="brand-mark" style={{ width: 46, height: 46, fontSize: 22, marginBottom: 14 }}>P</div>
        <h1 className="page-title" style={{ fontSize: 24 }}>Sign in to ProcureFlow</h1>
        <p className="page-sub" style={{ marginBottom: 20 }}>Enterprise procurement management — sign in with your workspace account.</p>
        {error && <ErrorBanner message={error} />}
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="email">Email</label>
            <input id="email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
          </div>
          <div className="field">
            <label htmlFor="password">Password</label>
            <input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
          </div>
          <Button type="submit" variant="primary" block disabled={submitting}>
            {submitting ? 'Signing in…' : 'Sign in'}
          </Button>
        </form>
        <p className="text-muted mt-16" style={{ fontSize: 12 }}>
          Demo credentials are listed in the README (admin@procureflow.local / DemoPass123!).
        </p>
        <p className="mt-8"><Link to="/" className="pill-link">← Back to home</Link></p>
      </div>
    </div>
  )
}
