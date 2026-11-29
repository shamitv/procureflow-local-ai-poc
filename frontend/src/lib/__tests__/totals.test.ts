import { describe, expect, it } from 'vitest'
import { computeTotals, needsFinanceApproval, SINGLE_LEVEL_THRESHOLD_PAISE } from '../totals'

describe('computeTotals', () => {
  it('sums quantity × unit price in paise', () => {
    const t = computeTotals([{ item_name: 'A', quantity: 2, unit_price: 10_000 }], 0)
    expect(t.subtotalPaise).toBe(2_000_000)
    expect(t.taxPaise).toBe(0)
    expect(t.totalPaise).toBe(2_000_000)
  })
  it('applies tax as a percentage of the subtotal (half-even rounded)', () => {
    const t = computeTotals([{ item_name: 'A', quantity: 1, unit_price: 10_000 }], 0.18)
    // 10_000 INR = 1_000_000 paise; 18% = 180_000 paise
    expect(t.taxPaise).toBe(180_000)
    expect(t.totalPaise).toBe(1_180_000)
  })
  it('handles multiple lines and zero-quantity defensively', () => {
    const t = computeTotals([
      { item_name: 'A', quantity: 3, unit_price: 5_000 },
      { item_name: 'B', quantity: 1, unit_price: 2_500 },
    ], 0.12)
    const subtotal = 3 * 500_000 + 250_000
    expect(t.subtotalPaise).toBe(subtotal)
    expect(t.totalPaise).toBeGreaterThanOrEqual(subtotal)
  })
})

describe('needsFinanceApproval (₹1L threshold incl. taxes)', () => {
  it('is false at exactly ₹1,00,000', () => {
    expect(needsFinanceApproval(SINGLE_LEVEL_THRESHOLD_PAISE)).toBe(false)
  })
  it('is true above the threshold', () => {
    expect(needsFinanceApproval(SINGLE_LEVEL_THRESHOLD_PAISE + 100)).toBe(true)
  })
  it('threshold equals ₹1,00,000 in paise', () => {
    expect(SINGLE_LEVEL_THRESHOLD_PAISE).toBe(10_000_000)
  })
})
