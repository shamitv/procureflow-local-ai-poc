import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import { api } from '../lib/api'
import type { ApprovalLatency, BudgetUtilizationItem, MonthlySpendItem, DashboardSummary } from '../types'
import { formatINR } from '../lib/format'
import { useAuth } from '../store/AuthContext'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import StatTile from '../components/ui/StatTile'
import { LoadingInline } from '../components/ui/Spinner'
import ErrorBanner from '../components/ui/ErrorBanner'
import EmptyState from '../components/ui/EmptyState'
import Badge from '../components/ui/Badge'

const QUICK_LINKS: Record<string, { to: string; label: string }[]> = {
  employee: [{ to: '/requests', label: 'View requests' }, { to: '/requests/new', label: 'New request' }, { to: '/quotations', label: 'Fetch quotations' }],
  dept_manager: [{ to: '/approvals', label: 'Approval queue' }, { to: '/budget', label: 'Budget utilization' }, { to: '/requests', label: 'Requests' }],
  finance_approver: [{ to: '/finance/approvals', label: 'Finance approvals' }, { to: '/budget', label: 'Budget utilization' }],
  procurement_officer: [{ to: '/purchase-orders', label: 'Purchase orders' }, { to: '/vendors', label: 'Vendors' }, { to: '/quotations', label: 'Quotations' }],
  admin: [{ to: '/admin/users', label: 'Users' }, { to: '/admin/departments', label: 'Departments' }, { to: '/admin/audit', label: 'Audit log' }, { to: '/admin/system', label: 'System health' }],
}

export default function Dashboard() {
  const summary = useQuery({ queryKey: ['dashboard', 'summary'], queryFn: () => api.get<DashboardSummary>('/api/v1/dashboards/summary') })
  const monthly = useQuery({ queryKey: ['dashboard', 'monthly-spend'], queryFn: () => api.get<{ items: MonthlySpendItem[] }>('/api/v1/dashboards/monthly-spend?months=6') })
  const latency = useQuery({ queryKey: ['dashboard', 'latency'], queryFn: () => api.get<ApprovalLatency>('/api/v1/dashboards/approval-latency') })
  const budgets = useQuery({ queryKey: ['dashboard', 'budgets'], queryFn: () => api.get<{ items: BudgetUtilizationItem[] }>('/api/v1/dashboards/budget-utilization') })

  if (summary.isLoading || monthly.isLoading || latency.isLoading || budgets.isLoading) {
    return <LoadingInline label="Loading dashboard…" />
  }
  const err = summary.error ?? monthly.error ?? latency.error ?? budgets.error
  if (err) return <ErrorBanner message={err instanceof Error ? err.message : 'Failed to load dashboard'} />

  const { user } = useAuth()
  const quickLinks = QUICK_LINKS[user?.role ?? ''] ?? []

  const s = summary.data!
  const months = monthly.data?.items ?? []
  const lat = latency.data
  const deptBudgets = budgets.data?.items ?? []

  return (
    <div>
      <PageHeader title="Dashboard" subtitle="Live procurement KPIs from the backend — role scoped to your access level." />

      <div className="grid-stats">
        <StatTile label="Total Requests" value={String(s.total_requests)} icon="📋" />
        <StatTile label="Pending Approval" value={String(s.pending_approval)} sub="Submitted or awaiting finance" icon="⏳" />
        <StatTile label="Approved" value={String(s.approved)} sub="Fully approved + fulfilled" icon="✅" />
        <StatTile label="Total Spend" value={formatINR(s.total_spend_paise)} sub={`${s.purchase_order_count} POs`} icon="💰" />
        <StatTile label="Budget Utilization" value={`${s.budget_utilization_pct.toFixed(1)}%`} sub={`of ${formatINR(s.budget_allocated_paise)} allocated`} icon="📊" />
      </div>

      <div className="grid-2 mb-16">
        <Card title="Monthly Spend (6 months)" pad>
          {months.length === 0 ? (
            <EmptyState title="No spend yet" message="Purchase orders will appear here once created." />
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={months} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)" />
                <XAxis dataKey="month" tickLine={false} axisLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                <YAxis tickFormatter={(v: number) => `₹${Math.round(v / 100 / 1000)}k`} tickLine={false} axisLine={false} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} width={52} />
                <Tooltip
                  cursor={{ fill: 'var(--surface-2)' }}
                  contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 10, fontSize: 12 }}
                  labelStyle={{ color: 'var(--text)', fontWeight: 700 }}
                  formatter={(value) => [formatINR(Number(value ?? 0)), 'Spend']}
                />
                <Bar dataKey="spend_paise" name="Spend" fill="#2563eb" radius={[6, 6, 0, 0]} maxBarSize={44} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </Card>

        <Card title="Approval Latency & Budgets" pad>
          <div className="stack">
            <div className="flex-between">
              <span className="stat-label">Avg approval time</span>
              <span className="mono" style={{ fontSize: 16, fontWeight: 700 }}>{lat?.average_days.toFixed(1) ?? '0.0'} days</span>
            </div>
            <p className="text-muted" style={{ margin: 0, fontSize: 12 }}>Based on {lat?.sample_size ?? 0} fully approved requests (submitted → updated).</p>
            {deptBudgets.length === 0 ? (
              <EmptyState title="No departments in scope" message="You have no department budget to display." />
            ) : deptBudgets.map((d) => {
              const used = d.reserved_budget_paise + d.committed_budget_paise + d.actual_budget_paise
              const cls = d.utilization_pct >= 90 ? 'over' : d.utilization_pct >= 70 ? 'warn' : ''
              return (
                <div key={d.id}>
                  <div className="flex-between" style={{ marginBottom: 5 }}>
                    <span style={{ fontWeight: 600, fontSize: 13 }}>{d.code} — {d.name}</span>
                    <span className="mono text-muted" style={{ fontSize: 12 }}>{d.utilization_pct.toFixed(1)}%</span>
                  </div>
                  <div className="util-bar" role="progressbar" aria-valuenow={Math.round(d.utilization_pct)} aria-valuemin={0} aria-valuemax={100} aria-label={`${d.code} budget utilization`}>
                    <div className={`util-fill ${cls}`} style={{ width: `${Math.min(100, d.utilization_pct)}%` }} />
                  </div>
                  <p className="text-muted mt-4" style={{ margin: '5px 0 0', fontSize: 11.5 }}>
                    Used {formatINR(used)} of {formatINR(d.allocated_budget_paise)} · Available {formatINR(d.available_budget_paise)}
                  </p>
                </div>
              )
            })}
          </div>
        </Card>
      </div>

      <Card title="Quick links" pad>
        <div className="row-actions" style={{ justifyContent: 'flex-start' }}>
          {quickLinks.map((l) => (
            <Link key={l.to} to={l.to} className="pill-link">{l.label} →</Link>
          ))}
        </div>
      </Card>
    </div>
  )
}
