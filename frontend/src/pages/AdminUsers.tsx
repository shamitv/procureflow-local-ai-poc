import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { Department, Page, User } from '../types'
import { roleLabel, formatDate } from '../lib/format'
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
import { useAuth } from '../store/AuthContext'

const ROLES = ['employee', 'dept_manager', 'finance_approver', 'procurement_officer', 'admin'] as const
interface FormState { email: string; full_name: string; password: string; role: string; department_id: number | null }
const EMPTY: FormState = { email: '', full_name: '', password: '', role: 'employee', department_id: null }

export default function AdminUsers() {
  const queryClient = useQueryClient()
  const { user: me } = useAuth()
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState<FormState>(EMPTY)
  const [error, setError] = useState<string | null>(null)

  const usersQuery = useQuery({ queryKey: ['users'], queryFn: () => api.get<Page<User>>('/api/v1/users?limit=200') })
  const deptsQuery = useQuery({ queryKey: ['departments'], queryFn: () => api.get<Page<Department>>('/api/v1/departments?limit=200') })
  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['users'] })

  const createMut = useMutation({
    mutationFn: (payload: FormState) => api.post<User>('/api/v1/users', payload),
    onSuccess: () => { invalidate(); closeForm() },
    onError: (e) => setError(e instanceof Error ? e.message : 'Create failed'),
  })
  const toggleActiveMut = useMutation({
    mutationFn: (u: User) => api.patch<User>(`/api/v1/users/${u.id}`, { is_active: !u.is_active }),
    onSuccess: invalidate,
    onError: (e) => setError(e instanceof Error ? e.message : 'Update failed'),
  })

  function openCreate() { setForm(EMPTY); setError(null); setShowForm(true) }
  function closeForm() { setShowForm(false); setForm(EMPTY) }

  if (usersQuery.isLoading || deptsQuery.isLoading) return <LoadingInline label="Loading users…" />
  if (usersQuery.error || !usersQuery.data) return <ErrorBanner message={usersQuery.error instanceof Error ? usersQuery.error.message : 'Failed to load users'} />

  const data = usersQuery.data
  const departments = deptsQuery.data?.items ?? []
  const deptName = new Map(departments.map((d) => [d.id, d.code]))

  const columns: Column<User>[] = [
    { key: 'name', header: 'Name', render: (u) => <span style={{ fontWeight: 700 }}>{u.full_name}</span> },
    { key: 'email', header: 'Email', render: (u) => <span className="text-muted">{u.email}</span> },
    { key: 'role', header: 'Role', render: (u) => roleLabel(u.role) },
    { key: 'dept', header: 'Dept', render: (u) => u.department_id != null ? <span className="mono text-muted">{deptName.get(u.department_id) ?? `#${u.department_id}`}</span> : <span className="text-muted">—</span> },
    { key: 'status', header: 'Status', render: (u) => <Badge status={u.is_active ? 'active' : 'inactive'} /> },
    { key: 'actions', header: '', render: (u) => (
      <div className="row-actions">
        {u.id !== me?.id && (
          <Button variant={u.is_active ? 'ghost' : 'secondary'} size="sm" onClick={() => toggleActiveMut.mutate(u)} disabled={toggleActiveMut.isPending}>
            {u.is_active ? 'Deactivate' : 'Activate'}
          </Button>
        )}
      </div>
    ) },
  ]

  return (
    <div>
      <PageHeader title="Users" subtitle="Administrator user management — role assignment and activation state." action={<Button variant="primary" size="sm" onClick={openCreate}>+ Add user</Button>} />
      {error && <ErrorBanner message={error} />}
      <Card pad>
        <DataTable columns={columns} rows={data.items} emptyMessage="No users found." />
      </Card>

      {showForm && (
        <Modal title="Add User" subtitle="New accounts receive the default demo password policy — set a strong one per your environment." onClose={closeForm} footer={
          <>
            <Button variant="secondary" onClick={closeForm}>Cancel</Button>
            <Button variant="primary" disabled={!form.email.trim() || !form.full_name.trim() || form.password.length < 8 || createMut.isPending} onClick={() => createMut.mutate(form)}>{createMut.isPending ? 'Creating…' : 'Create user'}</Button>
          </>
        }>
          <TextInput label="Full name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="Jane Doe" />
          <TextInput label="Email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="jane@example.com" />
          <TextInput label="Password (min 8 chars)" type="password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="••••••••" hint="Minimum 8 characters" />
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <SelectInput label="Role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} options={ROLES.map((r) => ({ value: r, label: roleLabel(r) }))} />
            <SelectInput label="Department" value={form.department_id != null ? String(form.department_id) : ''} placeholder="None" options={departments.map((d) => ({ value: String(d.id), label: `${d.code} — ${d.name}` }))} onChange={(e) => setForm({ ...form, department_id: e.target.value ? Number(e.target.value) : null })} />
          </div>
        </Modal>
      )}
    </div>
  )
}
