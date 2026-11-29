import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { Page, Vendor } from '../types'
import { formatDate } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import Badge from '../components/ui/Badge'
import DataTable, { type Column } from '../components/ui/DataTable'
import Button from '../components/ui/Button'
import Modal from '../components/ui/Modal'
import ErrorBanner from '../components/ui/ErrorBanner'
import { LoadingInline } from '../components/ui/Spinner'
import EmptyState from '../components/ui/EmptyState'
import { TextInput, SelectInput } from '../components/ui/FormField'

interface VendorForm { name: string; category: string; contact_email: string; phone: string; address: string; rating: number; status: 'active' | 'inactive'; supplier_service_ref: string }
const EMPTY: VendorForm = { name: '', category: 'general', contact_email: '', phone: '', address: '', rating: 3.0, status: 'active', supplier_service_ref: '' }

export default function Vendors() {
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Vendor | null>(null)
  const [form, setForm] = useState<VendorForm>(EMPTY)
  const [error, setError] = useState<string | null>(null)

  const query = useQuery({ queryKey: ['vendors'], queryFn: () => api.get<Page<Vendor>>('/api/v1/vendors?limit=100') })

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['vendors'] })

  const saveMut = useMutation({
    mutationFn: (payload: VendorForm) => editing ? api.patch<Vendor>(`/api/v1/vendors/${editing.id}`, payload) : api.post<Vendor>('/api/v1/vendors', payload),
    onSuccess: () => { invalidate(); closeForm() },
    onError: (e) => setError(e instanceof Error ? e.message : 'Save failed'),
  })
  const deactivateMut = useMutation({
    mutationFn: (id: number) => api.delete<unknown>(`/api/v1/vendors/${id}`),
    onSuccess: invalidate,
    onError: (e) => setError(e instanceof Error ? e.message : 'Deactivation failed'),
  })

  function openCreate() { setEditing(null); setForm(EMPTY); setError(null); setShowForm(true) }
  function openEdit(v: Vendor) {
    setEditing(v)
    setForm({ name: v.name, category: v.category, contact_email: v.contact_email ?? '', phone: v.phone ?? '', address: v.address ?? '', rating: v.rating, status: v.status, supplier_service_ref: v.supplier_service_ref ?? '' })
    setError(null); setShowForm(true)
  }
  function closeForm() { setShowForm(false); setEditing(null); setForm(EMPTY) }

  if (query.isLoading) return <LoadingInline label="Loading vendors…" />
  if (query.error || !query.data) return <ErrorBanner message={query.error instanceof Error ? query.error.message : 'Failed to load vendors'} />

  const data = query.data
  const columns: Column<Vendor>[] = [
    { key: 'name', header: 'Name', render: (v) => <span style={{ fontWeight: 700 }}>{v.name}</span> },
    { key: 'category', header: 'Category', render: (v) => <span className="text-muted">{v.category}</span> },
    { key: 'rating', header: 'Rating', render: (v) => <span className="mono">{Number(v.rating).toFixed(1)} ★</span> },
    { key: 'ref', header: 'Supplier ref', render: (v) => <span className="mono text-muted" style={{ fontSize: 11 }}>{v.supplier_service_ref ?? '—'}</span> },
    { key: 'status', header: 'Status', render: (v) => <Badge status={v.status} /> },
    { key: 'actions', header: '', render: (v) => (
      <div className="row-actions">
        <Button variant="secondary" size="sm" onClick={() => openEdit(v)}>Edit</Button>
        {v.status === 'active' && <Button variant="ghost" size="sm" onClick={() => deactivateMut.mutate(v.id)} disabled={deactivateMut.isPending}>Deactivate</Button>}
      </div>
    ) },
  ]

  return (
    <div>
      <PageHeader title="Vendors" subtitle="Supplier master data used for quotations and PO creation." action={<Button variant="primary" size="sm" onClick={openCreate}>+ Add vendor</Button>} />
      {error && <ErrorBanner message={error} />}
      <Card pad>
        <DataTable columns={columns} rows={data.items} emptyMessage="No vendors yet — add one to start fetching quotations." />
      </Card>

      {showForm && (
        <Modal title={editing ? `Edit ${editing.name}` : 'Add Vendor'} subtitle="Vendor details are used by the supplier service integration." onClose={closeForm} footer={
          <>
            <Button variant="secondary" onClick={closeForm}>Cancel</Button>
            <Button variant="primary" disabled={!form.name.trim() || saveMut.isPending} onClick={() => saveMut.mutate(form)}>{saveMut.isPending ? 'Saving…' : editing ? 'Save changes' : 'Create vendor'}</Button>
          </>
        }>
          <TextInput label="Name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Vendor name" />
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <TextInput label="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
            <TextInput label="Rating (0–5)" type="number" min={0} max={5} step={0.1} value={String(form.rating)} onChange={(e) => setForm({ ...form, rating: Number(e.target.value) })} />
          </div>
          <TextInput label="Contact email" type="email" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} placeholder="vendor@example.com" />
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <TextInput label="Phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            <TextInput label="Supplier service ref" value={form.supplier_service_ref} onChange={(e) => setForm({ ...form, supplier_service_ref: e.target.value })} placeholder="e.g. vendor-001" />
          </div>
          <TextInput label="Address" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          <SelectInput label="Status" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as 'active' | 'inactive' })} options={[{ value: 'active', label: 'Active' }, { value: 'inactive', label: 'Inactive' }]} />
        </Modal>
      )}
    </div>
  )
}
