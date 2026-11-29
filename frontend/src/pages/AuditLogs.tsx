import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, downloadCsv } from '../lib/api'
import type { AuditLogEntry, Page } from '../types'
import { formatDate } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import DataTable, { type Column } from '../components/ui/DataTable'
import Button from '../components/ui/Button'
import ErrorBanner from '../components/ui/ErrorBanner'
import { LoadingInline } from '../components/ui/Spinner'
import EmptyState from '../components/ui/EmptyState'
import { SelectInput } from '../components/ui/FormField'

export default function AuditLogs() {
  const [entityType, setEntityType] = useState('')
  const [exporting, setExporting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const query = useQuery({
    queryKey: ['audit-logs', entityType],
    queryFn: () => api.get<Page<AuditLogEntry>>(`/api/v1/audit-logs?limit=100${entityType ? `&entity_type=${entityType}` : ''}`),
  })

  async function handleExport() {
    setExporting(true); setError(null)
    try { await downloadCsv('/api/v1/export/audit.csv', 'audit-log.csv') } catch (e) { setError(e instanceof Error ? e.message : 'Export failed') } finally { setExporting(false) }
  }

  if (query.isLoading) return <LoadingInline label="Loading audit log…" />
  if (query.error || !query.data) return <ErrorBanner message={query.error instanceof Error ? query.error.message : 'Failed to load audit logs'} />

  const data = query.data
  const columns: Column<AuditLogEntry>[] = [
    { key: 'created_at', header: 'When', render: (a) => <span className="text-muted" style={{ fontSize: 12 }}>{formatDate(a.created_at)}</span> },
    { key: 'action', header: 'Action', render: (a) => <strong style={{ fontSize: 12.5 }}>{a.action}</strong> },
    { key: 'entity_type', header: 'Entity', render: (a) => <span className="mono text-muted" style={{ fontSize: 11.5 }}>{a.entity_type}{a.entity_id != null ? ` #${a.entity_id}` : ''}</span> },
    { key: 'actor', header: 'Actor', render: (a) => a.actor_user_id != null ? <span className="mono text-muted">#{a.actor_user_id}</span> : <span className="text-muted">—</span> },
    { key: 'details', header: 'Details', render: (a) => <span className="mono text-muted" style={{ fontSize: 11 }}>{a.details ? JSON.stringify(a.details).slice(0, 120) : '—'}</span> },
  ]

  return (
    <div>
      <PageHeader title="Audit Log" subtitle="Every state change is recorded here with actor and details — newest first." action={
        <Button variant="secondary" size="sm" onClick={handleExport} disabled={exporting}>{exporting ? 'Exporting…' : 'Export CSV'}</Button>
      } />
      {error && <ErrorBanner message={error} />}
      <Card pad style={{ marginBottom: 16 }}>
        <SelectInput label="Filter by entity type" value={entityType} placeholder="All entity types" options={['purchase_request', 'purchase_order', 'vendor', 'user', 'department', 'quotation'].map((t) => ({ value: t, label: t }))} onChange={(e) => setEntityType(e.target.value)} />
      </Card>
      <Card pad>
        <DataTable columns={columns} rows={data.items} emptyMessage="No audit entries match this filter yet." />
      </Card>
    </div>
  )
}
