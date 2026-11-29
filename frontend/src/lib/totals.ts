export interface LineItemDraft { item_name: string; quantity: number; unit_price: number }

/** Round half-even to an integer — mirrors the backend's ROUND_HALF_EVEN money math.
 * Approximate at exact .5 boundaries due to binary float representation; the backend is authoritative. */
function roundHalfEvenInt(x: number): number {
  const floor = Math.floor(x)
  const diff = x - floor
  if (diff < 0.5) return floor
  if (diff > 0.5) return floor + 1
  return floor % 2 === 0 ? floor : floor + 1
}

/** Compute subtotal/tax/total in paise (integer math mirroring the backend).
 * The tax rate shown here is informational only — the server always applies its own configured rate. */
export function computeTotals(lines: LineItemDraft[], taxRate: number) {
  const subtotal = lines.reduce((sum, l) => {
    const qty = Number.isFinite(l.quantity) ? l.quantity : 0
    const price = Number.isFinite(l.unit_price) ? l.unit_price : 0
    // Per-line conversion matches the backend: unit price → paise first, then × qty
    return sum + qty * roundHalfEvenInt(price * 100)
  }, 0)
  const tax = roundHalfEvenInt(subtotal * taxRate)
  return { subtotalPaise: subtotal, taxPaise: tax, totalPaise: subtotal + tax }
}

/** Threshold above which multi-level approval is required (₹1,00,000 incl. taxes). */
export const SINGLE_LEVEL_THRESHOLD_PAISE = 10_000_000

export function needsFinanceApproval(totalPaise: number): boolean {
  return totalPaise > SINGLE_LEVEL_THRESHOLD_PAISE
}
