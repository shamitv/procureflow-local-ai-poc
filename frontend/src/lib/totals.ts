export interface LineItemDraft { item_name: string; quantity: number; unit_price: number }

/** Compute subtotal/tax/total in paise (integer math mirroring the backend). */
export function computeTotals(lines: LineItemDraft[], taxRate: number) {
  const subtotal = Math.round(lines.reduce((sum, l) => sum + (Number.isFinite(l.quantity) ? l.quantity : 0) * (Number.isFinite(l.unit_price) ? l.unit_price : 0), 0) * 100)
  const tax = Math.floor(subtotal * taxRate)
  return { subtotalPaise: subtotal, taxPaise: tax, totalPaise: subtotal + tax }
}

/** Threshold above which multi-level approval is required (₹1,00,000 incl. taxes). */
export const SINGLE_LEVEL_THRESHOLD_PAISE = 10_000_000

export function needsFinanceApproval(totalPaise: number): boolean {
  return totalPaise > SINGLE_LEVEL_THRESHOLD_PAISE
}
