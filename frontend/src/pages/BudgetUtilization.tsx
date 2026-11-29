import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { BudgetUtilizationItem } from '../types'
import { formatINR } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import { LoadingInline } from '../components/ui/Spinner'
import ErrorBanner from '../components/ui/ErrorBanner'
import EmptyState from '../components/ui/EmptyState'

export default function BudgetUtilization() {
  const query = useQuery({
    queryKey: ['budget-utilization'],
    queryFn: () => api.get<{ items: BudgetUtilizationItem[] }>('/api/v1/dashboards/budget-utilization'),
  })

  if (query.isLoading) return <LoadingInline label="Loading budget utilization…" />
  if (query.error || !query.data) return <ErrorBanner message={query.error instanceof Error ? query.error.message : 'Failed to load budget data'} />

  const items = query.data.items
  const totals = items.reduce((acc, d) => ({
    allocated: acc.allocated + d.allocated_budget_paise,
    reserved: acc.reserved + d.reserved_budget_paise,
    committed: acc.committed + d.committed_budget_paise,
    actual: acc.actual + d.actual_budget_paise,
    available: acc.available + d.available_budget_paise,
  }), { allocated: 0, reserved: 0, committed: 0, actual: 0, available: 0 })

  return (
    <div>
      <PageHeader title="Budget Utilization" subtitle="Reserved → committed → actual budget flow across your departments." />
      <Card pad style={{ marginBottom: 16 }}>
        <h2 className="card-title">Portfolio totals</h2>
        <div className="grid-stats" style={{ marginBottom: 0 }}>
          <div className="stat-tile"><span className="stat-label">Allocated</span><span className="stat-value mono" style={{ fontSize: 20 }}>{formatINR(totals.allocated)}</span></div>
          <div className="stat-tile"><span className="stat-label">Reserved</span><span className="stat-value mono" style={{ fontSize: 20, color: 'var(--warning)' }}>{formatINR(totals.reserved)}</span></div>
          <div className="stat-tile"><span className="stat-label">Committed</span><span className="stat-value mono" style={{ fontSize: 20, color: 'var(--info)' }}>{formatINR(totals.committed)}</span></div>
          <div className="stat-tile"><span className="stat-label">Actual</span><span className="stat-value mono" style={{ fontSize: 20, color: 'var(--success)' }}>{formatINR(totals.actual)}</span></div>
          <div className="stat-tile"><span className="stat-label">Available</span><span className="stat-value mono" style={{ fontSize: 20 }}>{formatINR(totals.available)}</span></div>
        </div>
      </Card>

      {items.length === 0 ? (
        <Card pad><EmptyState title="No departments in scope" message="You have no department budget to display." /></Card>
      ) : items.map((d) => {
        const used = d.reserved_budget_paise + d.committed_budget_paise + d.actual_budget_paise
        const cls = d.utilization_pct >= 90 ? 'over' : d.utilization_pct >= 70 ? 'warn' : ''
        return (
          <Card key={d.id} title={`${d.code} — ${d.name}`} subtitle={`Allocated ${formatINR(d.allocated_budget_paise)} · Available ${formatINR(d.available_budget_paise)}`} pad style={{ marginBottom: 16 }}>
            <div className="flex-between mb-8"><span className="text-muted" style={{ fontSize: 12 }}>Utilization</span><strong className="mono">{d.utilization_pct.toFixed(1)}%</strong></div>
            <div className="util-bar" role="progressbar" aria-valuenow={Math.round(d.utilization_pct)} aria-valuemin={0} aria-valuemax={100} aria-label={`${d.code} budget utilization`}>
              <div className={`util-fill ${cls}`} style={{ width: `${Math.min(100, d.utilization_pct)}%` }} />
            </div>
            <table className="data-table mt-16">
              <thead><tr><th>Reserved</th><th>Committed</th><th>Actual</th><th>Available</th></tr></thead>
              <tbody>
                <tr>
                  <td className="mono" style={{ color: 'var(--warning)' }}>{formatINR(d.reserved_budget_paise)}</td>
                  <td className="mono" style={{ color: 'var(--info)' }}>{formatINR(d.committed_budget_paise)}</td>
                  <td className="mono" style={{ color: 'var(--success)' }}>{formatINR(d.actual_budget_paise)}</td>
                  <td className="mono">{formatINR(d.available_budget_paise)}</td>
                </tr>
              </tbody>
            </table>
            <p className="text-muted mt-8" style={{ marginBottom: 0, fontSize: 11.5 }}>Used {formatINR(used)} of allocated budget. Reconciled against the live backend on every load.</p>
          </Card>
        )
      })}
    </div>
  )
}
