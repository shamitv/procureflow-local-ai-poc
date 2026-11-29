export type Role = 'employee' | 'dept_manager' | 'finance_approver' | 'procurement_officer' | 'admin'

export interface User {
  id: number
  email: string
  full_name: string
  role: Role
  department_id: number | null
  is_active: boolean
  created_at: string
}

export interface Department {
  id: number
  code: string
  name: string
  allocated_budget_paise: number
  reserved_budget_paise: number
  committed_budget_paise: number
  actual_budget_paise: number
  available_budget_paise: number
  utilization_pct: number
  version: number
  created_at: string
}

export interface Vendor {
  id: number
  name: string
  category: string
  contact_email: string | null
  phone: string | null
  address: string | null
  rating: number
  status: 'active' | 'inactive'
  supplier_service_ref: string | null
  created_at: string
}

export interface LineItem {
  id?: number
  item_name: string
  sku: string | null
  quantity: number
  unit_price_paise: number
  line_total_paise: number
  sort_order: number
}

export type RequestStatus = 'draft' | 'submitted' | 'pending_finance' | 'fully_approved' | 'rejected' | 'cancelled' | 'fulfilled'

export interface Approval {
  id: number
  request_id: number
  approver_user_id: number
  level: 'manager' | 'finance'
  action: 'approve' | 'reject'
  comment: string | null
  created_at: string
}

export interface PurchaseRequest {
  id: number
  request_number: string
  requester_user_id: number
  department_id: number | null
  title: string
  description: string | null
  currency: string
  subtotal_paise: number
  tax_rate: number
  tax_paise: number
  total_paise: number
  status: RequestStatus
  rejection_reason: string | null
  submitted_at: string | null
  version: number
  created_at: string
  updated_at: string
  line_items: LineItem[]
  approvals: Approval[]
}

export interface POLine {
  id: number
  description: string
  quantity: number
  unit_price_paise: number
  line_total_paise: number
  sort_order: number
}

export interface PurchaseOrder {
  id: number
  po_number: string
  request_id: number
  vendor_id: number
  procurement_officer_user_id: number
  subtotal_paise: number
  tax_paise: number
  total_paise: number
  status: 'created' | 'fulfilled' | 'cancelled'
  created_at: string
  fulfilled_at: string | null
  lines: POLine[]
}

export interface Quotation {
  id: number
  vendor_id: number
  requested_by_user_id: number | null
  request_id: number | null
  item_description: string
  amount_paise: number | null
  availability_status: string | null
  delivery_days: number | null
  raw_response: Record<string, unknown> | null
  status: 'success' | 'failed' | 'timeout' | 'malformed'
  error_message: string | null
  fetched_at: string
}

export interface AuditLogEntry {
  id: number
  actor_user_id: number | null
  entity_type: string
  entity_id: number | null
  action: string
  details: Record<string, unknown> | null
  ip_address: string | null
  created_at: string
}

export interface DashboardSummary {
  total_requests: number
  pending_approval: number
  approved: number
  rejected: number
  fulfilled: number
  total_spend_paise: number
  purchase_order_count: number
  budget_utilization_pct: number
  budget_allocated_paise: number
  budget_used_paise: number
  department_count: number
}

export interface BudgetUtilizationItem {
  id: number
  code: string
  name: string
  allocated_budget_paise: number
  reserved_budget_paise: number
  committed_budget_paise: number
  actual_budget_paise: number
  available_budget_paise: number
  utilization_pct: number
}

export interface MonthlySpendItem {
  month: string
  spend_paise: number
}

export interface ApprovalLatency {
  average_days: number
  sample_size: number
}

export interface CompareResultItem {
  vendor_id: number
  vendor_name: string
  item_description: string
  status: 'success' | 'failed' | 'timeout' | 'malformed'
  amount_paise: number | null
  availability: string | null
  delivery_days: number | null
  error_message: string | null
  latency_ms: number
}

export interface CompareResponse {
  items: CompareResultItem[]
  best_price_vendor_id: number | null
  cheapest_delivery_vendor_id: number | null
}

export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}
