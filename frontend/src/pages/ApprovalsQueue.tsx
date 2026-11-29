import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { Page, PurchaseRequest } from '../types'
import { formatINR, formatDate } from '../lib/format'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import Button from '../components/ui/Button'
import Badge from '../components/ui/Badge'
import Modal from '../components/ui/Modal'
import ErrorBanner from '../components/ui/ErrorBanner'
import { LoadingInline } from '../components/ui/Spinner'
import EmptyState from '../components/ui/EmptyState'
import { TextArea } from '../components/ui/FormField'

export default function ApprovalsQueue({ status = 'submitted', title = 'Approval Queue', subtitle = 'Requests awaiting your manager-level sign-off in your department.' }: { status?: string; title?: string; subtitle?: string }) {
  const queryClient = useQueryClient()
  const [rejectTarget, setRejectTarget] = useState<PurchaseRequest | null>(null)
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)

  const query = useQuery({
    queryKey: ['approvals-queue', status],
    queryFn: () => api.get<Page<PurchaseRequest>>(`/api/v1/requests?status=${status}&limit=50`),
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['approvals-queue'] })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    queryClient.invalidateQueries({ queryKey: ['requests'] })
  }

  const approveMut = useMutation({
    mutationFn: (args: { id: number; comment?: string }) => api.post<PurchaseRequest>(`/api/v1/requests/${args.id}/approve`, args.comment ? { comment: args.comment } : {}),
    onSuccess: () => invalidate(),
    onError: (e) => setError(e instanceof Error ? e.message : 'Approval failed'),
  })
  const rejectMut = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) => api.post<PurchaseRequest>(`/api/v1/requests/${id}/reject`, { reason }),
    onSuccess: () => { invalidate(); setRejectTarget(null); setReason('') },
    onError: (e) => setError(e instanceof Error ? e.message : 'Rejection failed'),
  })

  if (query.isLoading) return <LoadingInline label="Loading approval queue…" />
  if (query.error || !query.data) return <ErrorBanner message={query.error instanceof Error ? query.error.message : 'Failed to load approvals'} />

  const items = query.data.items

  return (
    <div>
      <PageHeader title={title} subtitle={subtitle} />
      {error && <ErrorBanner message={error} />}
      {items.length === 0 ? (
        <Card pad><EmptyState title="Queue is clear" message="No requests are waiting for your approval right now." /></Card>
      ) : (
        <div className="stack">
          {items.map((r) => (
            <QueueCard key={r.id} request={r} onReject={(req) => { setRejectTarget(req); setReason('') }} approveMut={approveMut} rejectBusy={rejectMut.isPending} />
          ))}
        </div>
      )}

      {rejectTarget && (
        <Modal title={`Reject ${rejectTarget.request_number}?`} subtitle="The reservation will be released back to the department budget." onClose={() => setRejectTarget(null)} footer={
          <>
            <Button variant="secondary" onClick={() => setRejectTarget(null)}>Keep it</Button>
            <Button variant="danger" disabled={!reason.trim() || rejectMut.isPending} onClick={() => rejectMut.mutate({ id: rejectTarget.id, reason: reason.trim() })}>{rejectMut.isPending ? 'Rejecting…' : 'Confirm rejection'}</Button>
          </>
        }>
          <TextArea label="Reason for rejection" required value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Explain why this request is being rejected…" />
        </Modal>
      )}
    </div>
  )
}

function QueueCard({ request: r, onReject, approveMut, rejectBusy }: {
  request: PurchaseRequest
  onReject: (req: PurchaseRequest) => void
  approveMut: { mutate: (args: { id: number; comment?: string }) => void; isPending: boolean }
  rejectBusy: boolean
}) {
  const [comment, setComment] = useState('')
  return (
    <Card pad>
      <div className="flex-between" style={{ flexWrap: 'wrap', gap: 10 }}>
        <div style={{ minWidth: 0 }}>
          <Link to={`/requests/${r.id}`} style={{ fontWeight: 700, color: 'var(--text)', fontSize: 15 }}>{r.request_number} — {r.title}</Link>
          <p className="text-muted mt-4" style={{ margin: '6px 0 0', fontSize: 12 }}>
            Submitted by user #{r.requester_user_id} · {formatDate(r.submitted_at ?? r.created_at)} · {r.line_items.length} line item{r.line_items.length === 1 ? '' : 's'}
          </p>
        </div>
        <div className="stack" style={{ alignItems: 'flex-end', gap: 8 }}>
          <Badge status={r.status} />
          <span className="mono" style={{ fontWeight: 800, fontSize: 16 }}>{formatINR(r.total_paise)}</span>
        </div>
      </div>
      <hr className="divider" />
      <div className="row-actions" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
        <input
          aria-label="Approval comment"
          placeholder="Optional approval comment…"
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          style={{ maxWidth: 320, padding: '7px 10px', borderRadius: 8, border: '1px solid var(--border)', background: 'var(--surface)', color: 'var(--text)', fontFamily: 'inherit', fontSize: 12.5 }}
        />
        <div className="row-actions">
          <Button variant="secondary" size="sm" onClick={() => onReject(r)} disabled={approveMut.isPending || rejectBusy}>Reject</Button>
          <Button variant="primary" size="sm" onClick={() => approveMut.mutate({ id: r.id, comment: comment.trim() || undefined })} disabled={approveMut.isPending || rejectBusy}>Approve</Button>
        </div>
      </div>
    </Card>
  )
}
