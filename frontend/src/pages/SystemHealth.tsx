import { useEffect, useState } from 'react'
import { API_BASE } from '../lib/api'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import Badge from '../components/ui/Badge'
import Button from '../components/ui/Button'
import { LoadingInline } from '../components/ui/Spinner'
import ErrorBanner from '../components/ui/ErrorBanner'
import StatTile from '../components/ui/StatTile'

interface HealthResponse { status: string; database: string; service: string }

export default function SystemHealth() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [checkedAt, setCheckedAt] = useState<Date | null>(null)
  const [loading, setLoading] = useState(true)

  async function check() {
    setLoading(true); setError(null)
    try {
      const res = await fetch(`${API_BASE}/health`)
      if (!res.ok) throw new Error(`Health endpoint returned ${res.status}`)
      const body = await res.json() as HealthResponse
      setHealth(body)
      setCheckedAt(new Date())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Health check failed')
      setHealth(null)
    } finally { setLoading(false) }
  }

  useEffect(() => { check() }, [])

  return (
    <div>
      <PageHeader title="System Health" subtitle="Live status of the backend service and its database connection." action={<Button variant="secondary" size="sm" onClick={check} disabled={loading}>{loading ? 'Checking…' : 'Refresh'}</Button>} />
      {error && <ErrorBanner message={error} />}
      <div className="grid-stats mb-16">
        <StatTile label="Backend" value={health?.status === 'healthy' ? 'Healthy' : health ? 'Degraded' : 'Unknown'} icon="🖥️" sub={checkedAt ? `Checked ${checkedAt.toLocaleTimeString('en-IN')}` : undefined} />
        <StatTile label="Database" value={health?.database ?? '—'} icon="🗄️" sub="SQLite WAL mode" />
        <StatTile label="Service" value={health?.service ?? '—'} icon="⚙️" sub="ProcureFlow API" />
      </div>
      <Card title="Endpoint details" pad>
        {loading ? <LoadingInline label="Checking service…" /> : (
          <table className="data-table">
            <tbody>
              <tr><td style={{ fontWeight: 600 }}>GET /health</td><td><Badge status={health?.status === 'healthy' ? 'success' : 'failed'} /></td></tr>
              <tr><td style={{ fontWeight: 600 }}>API base URL</td><td className="mono text-muted">{import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8100'}</td></tr>
              <tr><td style={{ fontWeight: 600 }}>Database path</td><td className="mono text-muted">configured via DATABASE_PATH env var</td></tr>
            </tbody>
          </table>
        )}
      </Card>
    </div>
  )
}
