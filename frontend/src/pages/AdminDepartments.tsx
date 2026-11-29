import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { Department, Page } from '../types'
import { formatINR } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import DataTable, { type Column } from '../components/ui/DataTable'
import Button from '../components/ui/Button'
import Modal from '../components/ui/Modal'
import ErrorBanner from '../components/ui/ErrorBanner'
import { LoadingInline } from '../components/ui/Spinner'
import EmptyState from '../components/ui/EmptyState'
import { TextInput } from '../components/ui/FormField'

interface FormState { code: string; name: string; allocated_budget_rupees: number }
const EMPTY: FormState = { code: '', name: '', allocated_budget_rupees: 0 }

export default function AdminDepartments() {
  const queryClient = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Department | null>(null)
  const [form, setForm] = useState<FormState>(EMPTY)
  const [error, setError] = useState<string | null>(null)

  const query = useQuery({ queryKey: ['departments-admin'], queryFn: () => api.get<Page<Department>>('/api/v1/departments?limit=100') })
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['departments-admin'] })

  const saveMut = useMutation({
    mutationFn: (payload: FormState) => editing
      ? api.patch<Department>(`/api/v1/departments/${editing.id}`, { name: payload.name, allocated_budget_paise: Math.round(payload.allocated_budget_rupees * 100) })
      : api.post<Department>('/api/v1/departments', { code: payload.code, name: payload.name, allocated_budget_paise: Math.round(payload.allocated_budget_rupees * 100) }),
    onSuccess: () => { invalidate(); closeForm() },
    onError: (e) => setError(e instanceof Error ? e.message : 'Save failed'),
  })

  function openCreate() { setEditing(null); setForm(EMPTY); setError(null); setShowForm(true) }
  function openEdit(d: Department) {
    setEditing(d)
    setForm({ code: d.code, name: d.name, allocated_budget_rupees: Math.round(d.allocated_budget_paise / 100) })
    setError(null); setShowForm(true)
  }
  function closeForm() { setShowForm(false); setEditing(null); setForm(EMPTY) }

  if (query.isLoading) return <LoadingInline label="Loading departments…" />
  if (query.error || !query.data) return <ErrorBanner message={query.error instanceof Error ? query.error.message : 'Failed to load departments'} />

  const data = query.data
  const columns: Column<Department>[] = [
    { key: 'code', header: 'Code', render: (d) => <span className="mono" style={{ fontWeight: 700 }}>{d.code}</span> },
    { key: 'name', header: 'Name', render: (d) => d.name },
    { key: 'allocated', header: 'Allocated', render: (d) => formatINR(d.allocated_budget_paise) },
    { key: 'reserved', header: 'Reserved', render: (d) => <span className="mono" style={{ color: 'var(--warning)' }}>{formatINR(d.reserved_budget_paise)}</span> },
    { key: 'committed', header: 'Committed', render: (d) => <span className="mono" style={{ color: 'var(--info)' }}>{formatINR(d.committed_budget_paise)}</span> },
    { key: 'actual', header: 'Actual', render: (d) => <span className="mono" style={{ color: 'var(--success)' }}>{formatINR(d.actual_budget_paise)}</span> },
    { key: 'available', header: 'Available', render: (d) => <strong className="mono">{formatINR(d.available_budget_paise)}</strong> },
    { key: 'utilization', header: 'Utilization', render: (d) => `${d.utilization_pct.toFixed(1)}%` },
    { key: 'actions', header: '', render: (d) => <Button variant="secondary" size="sm" onClick={() => openEdit(d)}>Edit</Button> },
  ]

  return (
    <div>
      <PageHeader title="Departments" subtitle="Budget allocation and utilization across departments (admin write access)." action={<Button variant="primary" size="sm" onClick={openCreate}>+ Add department</Button>} />
      {error && <ErrorBanner message={error} />}
      <Card pad>
        <DataTable columns={columns} rows={data.items} emptyMessage="No departments yet." />
      </Card>

      {showForm && (
        <Modal title={editing ? `Edit ${editing.code}` : 'Add Department'} subtitle="Allocated budget must stay at or above committed usage." onClose={closeForm} footer={
          <>
            <Button variant="secondary" onClick={closeForm}>Cancel</Button>
            <Button variant="primary" disabled={!form.name.trim() || !form.allocated_budget_rupees || saveMut.isPending} onClick={() => saveMut.mutate(form)}>{saveMut.isPending ? 'Saving…' : editing ? 'Save changes' : 'Create department'}</Button>
          </>
        }>
          {!editing && <TextInput label="Code" required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} placeholder="ENG" hint="Unique uppercase code" />}
          <TextInput label="Name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Engineering" />
          <TextInput label="Allocated budget (₹)" type="number" min={0} step={1000} value={String(form.allocated_budget_rupees)} onChange={(e) => setForm({ ...form, allocated_budget_rupees: Number(e.target.value) })} />
        </Modal>
      )}
    </div>
  )
}
