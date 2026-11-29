import { describe, expect, it } from 'vitest'
import { formatINR, formatDate, statusLabel, roleLabel, paiseToRupees, rupeesToPaise } from '../format'

describe('formatINR', () => {
  it('formats paise as INR with en-IN grouping', () => {
    expect(formatINR(1_000_00)).toBe('₹1,000.00')
    expect(formatINR(123_456_789)).toContain('12,34,567') // Indian digit grouping (lakh style)
  })
  it('handles zero and nullish input without crashing', () => {
    expect(formatINR(0)).toBe('₹0.00')
    expect(formatINR(null)).toBe('₹0.00')
    expect(formatINR(undefined)).toBe('₹0.00')
  })
})

describe('paise conversion', () => {
  it('round-trips through rupees', () => {
    expect(rupeesToPaise(10_000)).toBe(1_000_000)
    expect(paiseToRupees(1_000_000)).toBe(10_000)
    expect(rupeesToPaise(19.99)).toBe(1999)
  })
})

describe('statusLabel / roleLabel', () => {
  it('maps known statuses to human labels', () => {
    expect(statusLabel('pending_finance')).toBe('Pending Finance')
    expect(statusLabel('fully_approved')).toBe('Fully Approved')
  })
  it('falls back to title-cased underscore replacement for unknown values', () => {
    expect(statusLabel('some_new_state')).toBe('Some New State')
  })
  it('maps roles to display names', () => {
    expect(roleLabel('dept_manager')).toBe('Department Manager')
    expect(roleLabel('procurement_officer')).toBe('Procurement Officer')
  })
})

describe('formatDate', () => {
  it('returns em dash for missing input', () => {
    expect(formatDate(null)).toBe('—')
    expect(formatDate(undefined)).toBe('—')
  })
  it('produces a non-empty string for valid ISO timestamps', () => {
    const out = formatDate('2026-11-28T10:00:00Z')
    expect(out.length).toBeGreaterThan(0)
    expect(out).not.toBe('—')
  })
})
