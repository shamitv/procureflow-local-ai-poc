import { writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const __dirname = path.dirname(fileURLToPath(import.meta.url))

const API = process.env.BACKEND_API_URL ?? 'http://127.0.0.1:8100'
const STATE_FILE = path.join(__dirname, '.e2e-state.json')

export default async function globalSetup() {
  const suffix = `${Date.now().toString(36)}`
  const password = 'E2ePass123!'

  async function apiFetch(pathname: string, init?: RequestInit) {
    const res = await fetch(`${API}${pathname}`, init)
    if (!res.ok) throw new Error(`${init?.method ?? 'GET'} ${pathname} → ${res.status}: ${await res.text()}`)
    return res.status === 204 ? null : res.json()
  }

  // Admin login
  const adminLogin = await apiFetch('/api/v1/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: 'admin@procureflow.local', password: 'DemoPass123!' }) })
  const adminToken = adminLogin.access_token as string
  const authHeaders = { 'Content-Type': 'application/json', Authorization: `Bearer ${adminToken}` }

  // Isolated E2E department (₹10L allocation) + tiny dept for budget-enforcement test (₹1,000)
  const suffixUpper = suffix.toUpperCase()
  const mainDept = await apiFetch('/api/v1/departments', { method: 'POST', headers: authHeaders, body: JSON.stringify({ code: `E2E-${suffixUpper}`, name: 'E2E Department', allocated_budget_paise: 100_000_000 }) })
  const tinyDept = await apiFetch('/api/v1/departments', { method: 'POST', headers: authHeaders, body: JSON.stringify({ code: `E2ET-${suffixUpper}`, name: 'E2E Tiny Department', allocated_budget_paise: 100_000 }) })

  async function createUser(email: string, fullName: string, role: string, departmentId: number | null) {
    return apiFetch('/api/v1/users', { method: 'POST', headers: authHeaders, body: JSON.stringify({ email, full_name: fullName, password, role, department_id: departmentId }) })
  }

  const manager = await createUser(`e2e-mgr-${suffix}@procureflow.local`, 'E2E Manager', 'dept_manager', mainDept.id)
  const employee = await createUser(`e2e-emp-${suffix}@procureflow.local`, 'E2E Employee', 'employee', mainDept.id)
  const finance = await createUser(`e2e-fin-${suffix}@procureflow.local`, 'E2E Finance', 'finance_approver', null)
  const procurement = await createUser(`e2e-proc-${suffix}@procureflow.local`, 'E2E Procurement', 'procurement_officer', null)
  const tinyEmployee = await createUser(`e2e-tiny-${suffix}@procureflow.local`, 'E2E Tiny Employee', 'employee', tinyDept.id)

  writeFileSync(STATE_FILE, JSON.stringify({
    suffix, password,
    deptId: mainDept.id, tinyDeptId: tinyDept.id,
    managerEmail: `e2e-mgr-${suffix}@procureflow.local`, employeeEmail: `e2e-emp-${suffix}@procureflow.local`,
    financeEmail: `e2e-fin-${suffix}@procureflow.local`, procurementEmail: `e2e-proc-${suffix}@procureflow.local`,
    tinyEmployeeEmail: `e2e-tiny-${suffix}@procureflow.local`,
    managerId: manager.id, employeeId: employee.id, financeId: finance.id, procurementId: procurement.id, tinyEmployeeId: tinyEmployee.id,
  }, null, 2))

  console.log(`[global-setup] E2E workspace ready (suffix=${suffix}) — ${mainDept.code} / ${tinyDept.code}`)
}
