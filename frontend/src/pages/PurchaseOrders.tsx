import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, downloadCsv } from '../lib/api'
import type { Page, PurchaseOrder, PurchaseRequest, Vendor } from '../types'
import { formatINR, formatDate } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import Badge from '../components/ui/Badge'
import DataTable, { type Column } from '../components/ui/DataTable'
import Button from '../components/ui/Button'
import Modal from '../components/ui/Modal'
import ErrorBanner from '../components/ui/ErrorBanner'
import { LoadingInline } from '../components/ui/Spinner'
import EmptyState from '../components/ui/EmptyState'
import Tabs from '../components/ui/Tabs'
import { SelectInput } from '../components/ui/FormField'

const STATUS_TABS = [
  { value: '', label: 'All' },
  { value: 'created', label: 'Created' },
  { value: 'fulfilled', label: 'Fulfilled' },
  { value: 'cancelled', label: 'Cancelled' },
]

export default function PurchaseOrders() {
  const queryClient = useQueryClient()
  const [status, setStatus] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [requestId, setRequestId] = useState<number | null>(null)
  const [vendorId, setVendorId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [exporting, setExporting] = useState(false)

  const poQuery = useQuery({
    queryKey: ['purchase-orders', status],
    queryFn: () => api.get<Page<PurchaseOrder>>(`/api/v1/purchase-orders?limit=100${status ? `&status=${status}` : ''}`),
  })
  const approvedQuery = useQuery({
    queryKey: ['requests', 'fully_approved'],
    queryFn: () => api.get<Page<PurchaseRequest>>('/api/v1/requests?status=fully_approved&limit=50'),
    enabled: showCreate,
  })
  const vendorsQuery = useQuery({
    queryKey: ['vendors', 'active'],
    queryFn: () => api.get<Page<Vendor>>('/api/v1/vendors?status=active&limit=200'),
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['purchase-orders'] })
    queryClient.invalidateQueries({ queryKey: ['requests'] })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const createMut = useMutation({
    mutationFn: () => api.post<PurchaseOrder>('/api/v1/purchase-orders', { request_id: requestId, vendor_id: vendorId }),
    onSuccess: () => { invalidate(); setShowCreate(false); setRequestId(null); setVendorId(null) },
    onError: (e) => setError(e instanceof Error ? e.message : 'PO creation failed'),
  })

  const fulfillMut = useMutation({
    mutationFn: (poId: number) => api.post<PurchaseOrder>(`/api/v1/purchase-orders/${poId}/fulfill`),
    onSuccess: invalidate,
    onError: (e) => setError(e instanceof Error ? e.message : 'Fulfillment failed'),
  })

  async function handleExport() {
    setExporting(true)
    try { await downloadCsv('/api/v1/export/purchase-orders.csv', 'purchase-orders.csv') } catch { /* ignore */ } finally { setExporting(false) }
  }

  const vendorName = useMemo(() => new Map((vendorsQuery.data?.items ?? []).map((v) => [v.id, v.name])), [vendorsQuery.data])

  if (poQuery.isLoading) return <LoadingInline label="Loading purchase orders…" />
  if (poQuery.error || !poQuery.data) return <ErrorBanner message={poQuery.error instanceof Error ? poQuery.error.message : 'Failed to load POs'} />

  const data = poQuery.data

  const columns: Column<PurchaseOrder>[] = [
    { key: 'po_number', header: 'PO Number', render: (p) => <span className="mono" style={{ fontWeight: 600 }}>{p.po_number}</span> },
    { key: 'request_id', header: 'Request', render: (p) => <Link to={`/requests/${p.request_id}`} className="pill-link">#{p.request_id}</Link> },
    { key: 'vendor_id', header: 'Vendor', render: (p) => <span>{vendorName.get(p.vendor_id) ?? `#${p.vendor_id}`}</span> },
    { key: 'total', header: 'Total', render: (p) => formatINR(p.total_paise) },
    { key: 'status', header: 'Status', render: (p) => <Badge status={p.status} /> },
    { key: 'created_at', header: 'Created', render: (p) => <span className="text-muted" style={{ fontSize: 12 }}>{formatDate(p.created_at)}</span> },
    { key: 'actions', header: '', render: (p) => p.status === 'created' ? <Button variant="primary" size="sm" onClick={() => fulfillMut.mutate(p.id)} disabled={fulfillMut.isPending}>Fulfill</Button> : null },
  ]

  return (
    <div>
      <PageHeader title="Purchase Orders" subtitle="Convert approved requests into POs and track fulfillment." action={
        <div className="row-actions">
          <Button variant="secondary" size="sm" onClick={handleExport} disabled={exporting}>{exporting ? 'Exporting…' : 'Export CSV'}</Button>
          <Button variant="primary" size="sm" onClick={() => setShowCreate(true)}>+ New PO</Button>
        </div>
      } />
      {error && <ErrorBanner message={error} />}
      <Tabs tabs={STATUS_TABS} active={status} onChange={setStatus} />
      <Card pad>
        <DataTable columns={columns} rows={data.items} emptyMessage="No purchase orders match this filter yet." />
      </Card>

      {showCreate && (
        <Modal title="Create Purchase Order" subtitle="Pick a fully approved request and an active vendor — the reservation will be committed atomically." onClose={() => setShowCreate(false)} footer={
          <>
            <Button variant="secondary" onClick={() => setShowCreate(false)}>Cancel</Button>
            <Button variant="primary" disabled={!requestId || !vendorId || createMut.isPending} onClick={() => createMut.mutate()}>{createMut.isPending ? 'Creating…' : 'Create PO'}</Button>
          </>
        }>
          {approvedQuery.isLoading || vendorsQuery.isLoading ? (
            <LoadingInline label="Loading options…" />
          ) : (
            <>
              <SelectInput label="Fully approved request" value={requestId ? String(requestId) : ''} placeholder="Choose a request…" options={(approvedQuery.data?.items ?? []).map((r) => ({ value: String(r.id), label: `${r.request_number} — ${r.title} (${formatINR(r.total_paise)})` }))} onChange={(e) => setRequestId(Number(e.target.value))} error={!approvedQuery.data?.items?.length ? 'No fully approved requests available' : undefined} />
              <SelectInput label="Vendor" value={vendorId ? String(vendorId) : ''} placeholder="Choose a vendor…" options={(vendorsQuery.data?.items ?? []).map((v) => ({ value: String(v.id), label: v.name }))} onChange={(e) => setVendorId(Number(e.target.value))} />
              {vendorName.size > 0 && vendorId && <p className="text-muted" style={{ fontSize: 12 }}>Selected vendor: {vendorName.get(vendorId)}</p>}
            </>
          )}
        </Modal>
      )}
    </div>
  )
}
