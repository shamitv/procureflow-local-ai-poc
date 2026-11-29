import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api, downloadCsv } from '../lib/api'
import type { Page, PurchaseRequest } from '../types'
import { formatINR, formatDate } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import Badge from '../components/ui/Badge'
import DataTable, { type Column } from '../components/ui/DataTable'
import Button from '../components/ui/Button'
import { LoadingInline } from '../components/ui/Spinner'
import ErrorBanner from '../components/ui/ErrorBanner'
import EmptyState from '../components/ui/EmptyState'
import Tabs from '../components/ui/Tabs'

const STATUS_TABS = [
  { value: '', label: 'All' },
  { value: 'draft', label: 'Drafts' },
  { value: 'submitted', label: 'Submitted' },
  { value: 'pending_finance', label: 'Pending Finance' },
  { value: 'fully_approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'fulfilled', label: 'Fulfilled' },
]

export default function RequestList() {
  const navigate = useNavigate()
  const [status, setStatus] = useState('')
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)

  const query = useQuery({
    queryKey: ['requests', status],
    queryFn: () => api.get<Page<PurchaseRequest>>(`/api/v1/requests?limit=100${status ? `&status=${status}` : ''}`),
  })

  async function handleExport() {
    setExporting(true); setExportError(null)
    try { await downloadCsv(`/api/v1/export/requests.csv${status ? `?status=${status}` : ''}`, 'requests.csv') }
    catch (e) { setExportError(e instanceof Error ? e.message : 'Export failed') }
    finally { setExporting(false) }
  }

  if (query.isLoading) return <LoadingInline label="Loading requests…" />
  if (query.error) return <ErrorBanner message={query.error instanceof Error ? query.error.message : 'Failed to load requests'} />

  const data = query.data!
  const columns: Column<PurchaseRequest>[] = [
    { key: 'request_number', header: 'Number', render: (r) => <span className="mono" style={{ fontWeight: 600 }}>{r.request_number}</span> },
    { key: 'title', header: 'Title', render: (r) => <Link to={`/requests/${r.id}`} style={{ color: 'var(--text)', fontWeight: 600 }}>{r.title}</Link> },
    { key: 'total', header: 'Total', render: (r) => formatINR(r.total_paise) },
    { key: 'status', header: 'Status', render: (r) => <Badge status={r.status} /> },
    { key: 'created_at', header: 'Created', render: (r) => <span className="text-muted" style={{ fontSize: 12 }}>{formatDate(r.created_at)}</span> },
    { key: 'actions', header: '', render: (r) => <Button variant="secondary" size="sm" onClick={() => navigate(`/requests/${r.id}`)}>Open</Button> },
  ]

  return (
    <div>
      <PageHeader title="Purchase Requests" subtitle={`${data.total} request${data.total === 1 ? '' : 's'} in your scope`} action={
        <Button variant="secondary" size="sm" onClick={handleExport} disabled={exporting}>{exporting ? 'Exporting…' : 'Export CSV'}</Button>
      } />
      {exportError && <ErrorBanner message={exportError} />}
      <Tabs tabs={STATUS_TABS} active={status} onChange={setStatus} />
      <Card pad>
        <DataTable columns={columns} rows={data.items} emptyMessage="No requests match this filter yet." />
      </Card>
    </div>
  )
}
