import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { CompareResponse, Page, Quotation, Vendor } from '../types'
import { formatINR, formatDate } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import Badge from '../components/ui/Badge'
import Button from '../components/ui/Button'
import ErrorBanner from '../components/ui/ErrorBanner'
import { LoadingInline } from '../components/ui/Spinner'
import EmptyState from '../components/ui/EmptyState'
import DataTable, { type Column } from '../components/ui/DataTable'
import { TextInput, SelectInput } from '../components/ui/FormField'

// Simulate failure hooks exist for local development only; they are hidden unless the
// app was built with VITE_ENABLE_TEST_HOOKS=true (and the backend ENABLE_TEST_HOOKS=true).
const TEST_HOOKS_ENABLED = import.meta.env.VITE_ENABLE_TEST_HOOKS === 'true'

export default function Quotations() {
  const queryClient = useQueryClient()
  const [vendorId, setVendorId] = useState<number | null>(null)
  const [itemDescription, setItemDescription] = useState('')
  const [qty, setQty] = useState(1)
  const [simulate, setSimulate] = useState<'none' | 'timeout' | 'malformed' | 'unavailable' | 'slow'>('none')
  const [error, setError] = useState<string | null>(null)
  const [lastQuote, setLastQuote] = useState<Quotation | null>(null)
  const [compareItems, setCompareItems] = useState<{ vendor_id: number; item_description: string; qty: number }[]>([])
  const [compareResult, setCompareResult] = useState<CompareResponse | null>(null)

  const vendorsQuery = useQuery({ queryKey: ['vendors', 'active'], queryFn: () => api.get<Page<Vendor>>('/api/v1/vendors?status=active&limit=200') })
  const historyQuery = useQuery({ queryKey: ['quotations'], queryFn: () => api.get<Page<Quotation>>('/api/v1/quotations?limit=15') })

  const fetchMut = useMutation({
    mutationFn: () => api.post<Quotation>('/api/v1/quotations/fetch', { vendor_id: vendorId, item_description: itemDescription.trim(), qty, simulate }),
    onSuccess: (q) => { setLastQuote(q); setError(null); queryClient.invalidateQueries({ queryKey: ['quotations'] }) },
    onError: (e) => setError(e instanceof Error ? e.message : 'Fetch failed'),
  })

  const compareMut = useMutation({
    mutationFn: () => api.post<CompareResponse>('/api/v1/quotations/compare', { items: compareItems }),
    onSuccess: (r) => { setCompareResult(r); setError(null); queryClient.invalidateQueries({ queryKey: ['quotations'] }) },
    onError: (e) => setError(e instanceof Error ? e.message : 'Compare failed'),
  })

  if (vendorsQuery.isLoading || historyQuery.isLoading) return <LoadingInline label="Loading quotations…" />
  if (vendorsQuery.error || !vendorsQuery.data) return <ErrorBanner message={vendorsQuery.error instanceof Error ? vendorsQuery.error.message : 'Failed to load vendors'} />

  const vendors = vendorsQuery.data.items

  function addToCompare() {
    if (!vendorId || !itemDescription.trim()) return
    setCompareItems((items) => {
      const existing = items.findIndex((i) => i.vendor_id === vendorId && i.item_description === itemDescription.trim())
      if (existing >= 0) return items // one row per vendor+item
      return [...items, { vendor_id: vendorId, item_description: itemDescription.trim(), qty }]
    })
  }

  const historyColumns: Column<Quotation>[] = [
    { key: 'item', header: 'Item', render: (q) => <span style={{ fontWeight: 600 }}>{q.item_description}</span> },
    { key: 'amount', header: 'Amount', render: (q) => q.status === 'success' ? formatINR(q.amount_paise) : <span className="text-muted">—</span> },
    { key: 'delivery', header: 'Delivery', render: (q) => q.delivery_days != null ? `${q.delivery_days}d` : '—' },
    { key: 'status', header: 'Status', render: (q) => <Badge status={q.status} /> },
    { key: 'fetched_at', header: 'Fetched', render: (q) => <span className="text-muted" style={{ fontSize: 12 }}>{formatDate(q.fetched_at)}</span> },
  ]

  return (
    <div>
      <PageHeader title="Supplier Quotations" subtitle="Fetch live quotes from the mock supplier service via PycURL — every attempt is logged for audit." />
      {error && <ErrorBanner message={error} />}

      <div className="grid-2 mb-16">
        <Card title="Fetch a quote" pad>
          <SelectInput label="Vendor" value={vendorId ? String(vendorId) : ''} placeholder="Choose a vendor…" options={vendors.map((v) => ({ value: String(v.id), label: v.name }))} onChange={(e) => setVendorId(Number(e.target.value))} />
          <TextInput label="Item description" value={itemDescription} onChange={(e) => setItemDescription(e.target.value)} placeholder="e.g. Laptop stands" required />
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <TextInput label="Quantity" type="number" min={1} step={1} value={String(qty)} onChange={(e) => setQty(Math.max(1, Number(e.target.value) || 1))} />
            {TEST_HOOKS_ENABLED && (
              <SelectInput label="Simulate failure" value={simulate} onChange={(e) => setSimulate(e.target.value as typeof simulate)} options={[{ value: 'none', label: 'None (real call)' }, { value: 'timeout', label: 'Timeout' }, { value: 'malformed', label: 'Malformed response' }, { value: 'unavailable', label: 'Service unavailable' }, { value: 'slow', label: 'Slow response' }]} hint="Dev-only failure hooks — hidden unless VITE_ENABLE_TEST_HOOKS=true was set at build time" />
            )}
          </div>
          <Button variant="primary" block disabled={!vendorId || !itemDescription.trim() || fetchMut.isPending} onClick={() => fetchMut.mutate()}>{fetchMut.isPending ? 'Fetching…' : 'Fetch quote'}</Button>
          {lastQuote && (
            <div className={`mt-16 ${lastQuote.status === 'success' ? 'success-banner' : 'error-banner'}`} role="status">
              {lastQuote.status === 'success'
                ? <>✅ Quote received — {formatINR(lastQuote.amount_paise)} · {lastQuote.delivery_days} days delivery · availability “{lastQuote.availability_status}”</>
                : <>⚠️ {lastQuote.status === 'timeout' ? 'Supplier timed out' : lastQuote.status === 'malformed' ? 'Malformed supplier response' : 'Supplier unavailable'} — logged as a failed attempt: {lastQuote.error_message ?? 'no details'}</>}
            </div>
          )}
        </Card>

        <Card title="Compare vendors" pad>
          <p className="text-muted" style={{ fontSize: 12, marginTop: 0 }}>Add the same item across multiple vendors, then compare price and delivery.</p>
          <Button variant="secondary" size="sm" disabled={!vendorId || !itemDescription.trim()} onClick={addToCompare}>+ Add to comparison</Button>
          {compareItems.length > 0 && (
            <ul style={{ paddingLeft: 18, margin: '10px 0', display: 'flex', flexDirection: 'column', gap: 4 }}>
              {compareItems.map((ci) => {
                const v = vendors.find((x) => x.id === ci.vendor_id)
                return <li key={`${ci.vendor_id}-${ci.item_description}`} style={{ fontSize: 12.5 }}>{v?.name ?? `Vendor #${ci.vendor_id}`} — “{ci.item_description}” × {ci.qty}</li>
              })}
            </ul>
          )}
          <Button variant="primary" block disabled={compareItems.length === 0 || compareMut.isPending} onClick={() => compareMut.mutate()}>{compareMut.isPending ? 'Comparing…' : 'Compare quotes'}</Button>
          {compareResult && (
            <div className="stack mt-16" style={{ gap: 8 }}>
              {compareResult.items.map((it) => (
                <div key={it.vendor_id} className="flex-between" style={{ borderBottom: '1px solid var(--border)', paddingBottom: 6 }}>
                  <span style={{ fontSize: 12.5 }}>{it.vendor_name} <Badge status={it.status} /></span>
                  <span className="mono" style={{ fontWeight: 700 }}>{it.amount_paise != null ? formatINR(it.amount_paise) : '—'}</span>
                </div>
              ))}
              {compareResult.best_price_vendor_id != null && <p className="text-muted" style={{ margin: 0, fontSize: 12 }}>Best price: vendor #{compareResult.best_price_vendor_id} · Fastest delivery: vendor #{compareResult.cheapest_delivery_vendor_id}</p>}
            </div>
          )}
        </Card>
      </div>

      <Card title="Recent attempts (audit trail)" pad>
        <DataTable columns={historyColumns} rows={historyQuery.data?.items ?? []} emptyMessage="No quotation attempts yet — fetch one above." />
      </Card>
    </div>
  )
}
