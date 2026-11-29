import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import type { PurchaseRequest } from '../types'
import { formatINR } from '../lib/format'
import { computeTotals, needsFinanceApproval } from '../lib/totals'
import PageHeader from '../components/ui/PageHeader'
import Card from '../components/ui/Card'
import Button from '../components/ui/Button'
import ErrorBanner from '../components/ui/ErrorBanner'
import { TextInput } from '../components/ui/FormField'

interface LineDraft { item_name: string; quantity: number; unit_price: number }

export default function RequestNew() {
  const navigate = useNavigate()
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  // Informational only — the server always applies its configured tax rate (default 18%)
  const DISPLAYED_TAX_RATE_PCT = 18
  const [lines, setLines] = useState<LineDraft[]>([{ item_name: '', quantity: 1, unit_price: 0 }])
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const taxRate = DISPLAYED_TAX_RATE_PCT / 100
  const totals = useMemo(() => computeTotals(lines, taxRate), [lines])
  const multiLevel = needsFinanceApproval(totals.totalPaise)

  function updateLine(i: number, patch: Partial<LineDraft>) {
    setLines((ls) => ls.map((l, idx) => (idx === i ? { ...l, ...patch } : l)))
  }
  function addLine() { setLines((ls) => [...ls, { item_name: '', quantity: 1, unit_price: 0 }]) }
  function removeLine(i: number) { setLines((ls) => (ls.length <= 1 ? ls : ls.filter((_, idx) => idx !== i))) }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    if (!title.trim()) return setError('A title is required')
    if (lines.some((l) => !l.item_name.trim() || !Number.isFinite(l.quantity) || l.quantity < 1 || !Number.isFinite(l.unit_price) || l.unit_price < 0)) {
      return setError('Every line needs an item name, a quantity ≥ 1 and a unit price ≥ 0')
    }
    setSubmitting(true)
    try {
      const created = await api.post<PurchaseRequest>('/api/v1/requests', {
        title: title.trim(),
        description: description.trim() || undefined,
        lines: lines.map((l) => ({ item_name: l.item_name.trim(), quantity: Math.round(l.quantity), unit_price: Number(l.unit_price) })),
      })
      navigate(`/requests/${created.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create request')
    } finally { setSubmitting(false) }
  }

  return (
    <div style={{ maxWidth: 860 }}>
      <PageHeader title="New Purchase Request" subtitle="Draft a purchase request — it is saved as draft; submit separately to reserve budget." />
      {error && <ErrorBanner message={error} />}
      <form onSubmit={handleSubmit}>
        <Card title="Request details" pad>
          <TextInput label="Title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Q1 laptop refresh" required />
          <div className="field">
            <label htmlFor="description">Description</label>
            <textarea id="description" rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Optional context for approvers…" />
          </div>
          <div className="field">
            <label>Tax</label>
            <p className="text-muted" style={{ margin: 0, fontSize: 13 }}>
              GST is applied by the server at its configured rate (default {DISPLAYED_TAX_RATE_PCT}%) — it cannot be changed here.
            </p>
          </div>
        </Card>

        <Card title="Line items" pad style={{ marginTop: 16 }}>
          {lines.map((line, i) => (
            <div key={i} className="stack" style={{ gap: 8, paddingBottom: 14, borderBottom: i < lines.length - 1 ? '1px solid var(--border)' : undefined, marginBottom: i < lines.length - 1 ? 14 : 0 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '2fr 90px 130px auto', gap: 10, alignItems: 'end' }}>
                <TextInput label={i === 0 ? 'Item name' : ''} value={line.item_name} onChange={(e) => updateLine(i, { item_name: e.target.value })} placeholder="Item description" required={i === 0} />
                <TextInput label={i === 0 ? 'Qty' : ''} type="number" min={1} step={1} value={String(line.quantity)} onChange={(e) => updateLine(i, { quantity: Number(e.target.value) })} />
                <TextInput label={i === 0 ? 'Unit price (₹)' : ''} type="number" min={0} step="0.01" value={String(line.unit_price)} onChange={(e) => updateLine(i, { unit_price: Number(e.target.value) })} />
                <Button variant="ghost" size="sm" type="button" aria-label="Remove line" disabled={lines.length <= 1} onClick={() => removeLine(i)} style={{ marginBottom: i === 0 ? 14 : 0 }}>✕</Button>
              </div>
            </div>
          ))}
          <Button variant="secondary" size="sm" type="button" onClick={addLine}>+ Add line item</Button>
        </Card>

        <Card title="Totals" pad style={{ marginTop: 16 }}>
          <div className="stack" style={{ gap: 8 }}>
            <div className="flex-between"><span className="text-muted">Subtotal</span><span className="mono">{formatINR(totals.subtotalPaise)}</span></div>
            <div className="flex-between"><span className="text-muted">Tax (~{DISPLAYED_TAX_RATE_PCT}%, server-applied)</span><span className="mono">{formatINR(totals.taxPaise)}</span></div>
            <hr className="divider" />
            <div className="flex-between"><strong>Total</strong><strong className="mono" style={{ fontSize: 18 }}>{formatINR(totals.totalPaise)}</strong></div>
            <p className="text-muted" style={{ margin: 0, fontSize: 12 }}>
              {multiLevel
                ? `Above ₹1,00,000 — will require Department Manager + Finance Approver sign-off.`
                : `At or below ₹1,00,000 — requires Department Manager approval only.`}
            </p>
          </div>
        </Card>

        <div className="row-actions mt-16">
          <Button type="button" variant="secondary" onClick={() => navigate('/requests')}>Cancel</Button>
          <Button type="submit" variant="primary" disabled={submitting || !title.trim()}>{submitting ? 'Creating…' : 'Create draft request'}</Button>
        </div>
      </form>
    </div>
  )
}
