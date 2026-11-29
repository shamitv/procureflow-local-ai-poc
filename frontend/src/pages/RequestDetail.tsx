import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { PurchaseRequest } from '../types'
import { formatINR, formatDate, statusLabel } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import Badge from '../components/ui/Badge'
import Button from '../components/ui/Button'
import Modal from '../components/ui/Modal'
import ErrorBanner from '../components/ui/ErrorBanner'
import { LoadingInline } from '../components/ui/Spinner'
import EmptyState from '../components/ui/EmptyState'

export default function RequestDetail() {
  const { requestId } = useParams<{ requestId: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [confirmAction, setConfirmAction] = useState<null | 'submit' | 'cancel'>(null)
  const [error, setError] = useState<string | null>(null)

  const id = Number(requestId)
  const query = useQuery({ queryKey: ['requests', id], queryFn: () => api.get<PurchaseRequest>(`/api/v1/requests/${id}`), enabled: Number.isFinite(id) })

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['requests'] })

  const submitMut = useMutation({
    mutationFn: () => api.post<PurchaseRequest>(`/api/v1/requests/${id}/submit`),
    onSuccess: () => { invalidate(); setConfirmAction(null) },
    onError: (e) => { setError(e instanceof Error ? e.message : 'Submit failed'); setConfirmAction(null) },
  })
  const cancelMut = useMutation({
    mutationFn: () => api.post<PurchaseRequest>(`/api/v1/requests/${id}/cancel`),
    onSuccess: () => { invalidate(); setConfirmAction(null) },
    onError: (e) => { setError(e instanceof Error ? e.message : 'Cancel failed'); setConfirmAction(null) },
  })

  if (query.isLoading) return <LoadingInline label="Loading request…" />
  if (query.error || !query.data) return <ErrorBanner message={query.error instanceof Error ? query.error.message : 'Request not found'} />

  const r = query.data
  const isDraft = r.status === 'draft'
  const canCancel = r.status === 'draft' || r.status === 'submitted'

  return (
    <div>
      <PageHeader title={r.request_number} subtitle={r.title} action={<Link to="/requests" className="pill-link">← All requests</Link>} />
      {error && <ErrorBanner message={error} />}
      <Card pad style={{ marginBottom: 16 }}>
        <div className="flex-between" style={{ flexWrap: 'wrap', gap: 10 }}>
          <Badge status={r.status} />
          <span className="text-muted" style={{ fontSize: 12 }}>Created {formatDate(r.created_at)} · Updated {formatDate(r.updated_at)}</span>
        </div>
        {r.description && <p style={{ marginTop: 14, color: 'var(--text-muted)' }}>{r.description}</p>}
        {r.rejection_reason && (
          <div className="error-banner" role="note" style={{ marginTop: 14 }}>Rejected — reason: {r.rejection_reason}</div>
        )}
      </Card>

      <div className="grid-2 mb-16">
        <Card title="Line items" pad>
          <table className="data-table">
            <thead><tr><th>Item</th><th>Qty</th><th>Unit price</th><th>Total</th></tr></thead>
            <tbody>
              {r.line_items.map((li) => (
                <tr key={li.id ?? li.item_name}>
                  <td style={{ fontWeight: 600 }}>{li.item_name}{li.sku ? <span className="text-muted mono" style={{ display: 'block', fontSize: 11 }}>SKU {li.sku}</span> : null}</td>
                  <td className="mono">{li.quantity}</td>
                  <td className="mono">{formatINR(li.unit_price_paise)}</td>
                  <td className="mono">{formatINR(li.line_total_paise)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr><td colSpan={3} className="text-muted" style={{ textAlign: 'right' }}>Subtotal</td><td className="mono">{formatINR(r.subtotal_paise)}</td></tr>
              <tr><td colSpan={3} className="text-muted" style={{ textAlign: 'right' }}>Tax ({Math.round(r.tax_rate * 100)}%)</td><td className="mono">{formatINR(r.tax_paise)}</td></tr>
              <tr><td colSpan={3} style={{ textAlign: 'right', fontWeight: 700 }}>Total</td><td className="mono" style={{ fontWeight: 800, fontSize: 15 }}>{formatINR(r.total_paise)}</td></tr>
            </tfoot>
          </table>
        </Card>

        <div className="stack">
          <Card title="Approval timeline" pad>
            {r.approvals.length === 0 ? (
              <EmptyState title="No approvals yet" message={isDraft ? 'Submit the request to begin the approval workflow.' : 'Awaiting approval at the current level.'} />
            ) : (
              <ol style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
                {r.approvals.map((a) => (
                  <li key={a.id} style={{ borderLeft: `3px solid ${a.action === 'approve' ? 'var(--success)' : 'var(--danger)'}`, paddingLeft: 12 }}>
                    <div className="flex-between"><strong style={{ fontSize: 13 }}>{statusLabel(a.level)} — {a.action === 'approve' ? 'Approved' : 'Rejected'}</strong><span className="text-muted" style={{ fontSize: 11 }}>{formatDate(a.created_at)}</span></div>
                    {a.comment && <p className="text-muted" style={{ margin: '4px 0 0', fontSize: 12 }}>“{a.comment}”</p>}
                  </li>
                ))}
              </ol>
            )}
          </Card>

          {isDraft && (
            <Card title="Actions" pad>
              <Button variant="primary" block onClick={() => setConfirmAction('submit')} disabled={submitMut.isPending || cancelMut.isPending}>Submit for approval</Button>
              <Button variant="ghost" block style={{ marginTop: 8 }} onClick={() => setConfirmAction('cancel')} disabled={submitMut.isPending || cancelMut.isPending}>Cancel draft</Button>
              <p className="text-muted mt-8" style={{ fontSize: 11.5, marginBottom: 0 }}>Submission reserves budget against your department immediately.</p>
            </Card>
          )}
          {r.status === 'submitted' && canCancel && (
            <Card title="Actions" pad>
              <Button variant="danger" block onClick={() => setConfirmAction('cancel')} disabled={cancelMut.isPending}>Cancel & release reservation</Button>
              <p className="text-muted mt-8" style={{ fontSize: 11.5, marginBottom: 0 }}>Cancelling releases the reserved budget back to the department.</p>
            </Card>
          )}
        </div>
      </div>

      {confirmAction && (
      <Modal title={confirmAction === 'submit' ? 'Submit request for approval?' : 'Cancel this request?'} subtitle={confirmAction === 'submit' ? 'This will reserve budget against your department and lock the request for editing.' : 'This cannot be undone — the request will be cancelled.'} onClose={() => setConfirmAction(null)} footer={
        <>
          <Button variant="secondary" onClick={() => setConfirmAction(null)}>Keep it</Button>
          {confirmAction === 'submit'
            ? <Button variant="primary" disabled={submitMut.isPending} onClick={() => submitMut.mutate()}>{submitMut.isPending ? 'Submitting…' : 'Confirm submit'}</Button>
            : <Button variant="danger" disabled={cancelMut.isPending} onClick={() => cancelMut.mutate()}>{cancelMut.isPending ? 'Cancelling…' : 'Confirm cancel'}</Button>}
        </>
      }>
        <p style={{ margin: 0 }}>Total: <strong className="mono">{formatINR(r.total_paise)}</strong> · Status: <Badge status={r.status} /></p>
      </Modal>
      )}
    </div>
  )
}
