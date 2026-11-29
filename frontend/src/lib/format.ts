export function paiseToRupees(paise: number): number {
  return paise / 100
}

export function rupeesToPaise(rupees: number): number {
  return Math.round(rupees * 100)
}

export function formatINR(paise: number | null | undefined): string {
  if (paise === null || paise === undefined || Number.isNaN(paise)) return '₹0.00'
  const rupees = paise / 100
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(rupees)
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
  } catch {
    return iso
  }
}

export function statusLabel(status: string): string {
  const map: Record<string, string> = {
    draft: 'Draft',
    submitted: 'Submitted',
    pending_finance: 'Pending Finance',
    fully_approved: 'Fully Approved',
    rejected: 'Rejected',
    cancelled: 'Cancelled',
    fulfilled: 'Fulfilled',
    created: 'Created',
    active: 'Active',
    inactive: 'Inactive',
    success: 'Success',
    failed: 'Failed',
    timeout: 'Timeout',
    malformed: 'Malformed',
  }
  return map[status] ?? status.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export function roleLabel(role: string): string {
  const map: Record<string, string> = {
    employee: 'Employee',
    dept_manager: 'Department Manager',
    finance_approver: 'Finance Approver',
    procurement_officer: 'Procurement Officer',
    admin: 'Administrator',
  }
  return map[role] ?? role
}
