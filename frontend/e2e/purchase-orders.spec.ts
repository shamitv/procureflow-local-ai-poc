import { test, expect, type APIRequestContext } from '@playwright/test'
import { loadState, loginAs, uniqueTitle } from './helpers'

const API = process.env.BACKEND_API_URL ?? 'http://127.0.0.1:8100'

async function apiLogin(request: APIRequestContext, email: string, password: string) {
  const res = await request.post(`${API}/api/v1/auth/login`, { data: { email, password } })
  if (!res.ok()) throw new Error(`login failed for ${email}: ${res.status()} ${await res.text()}`)
  return (await res.json()).access_token as string
}

test.describe('Purchase orders', () => {
  let approvedRequestId: number
  let vendorId: number

  test.beforeAll(async ({ request }) => {
    const s = loadState()
    // Seed a fully-approved single-level request via the API so the UI only exercises PO creation + fulfillment
    const empToken = await apiLogin(request, s.employeeEmail, s.password)
    const title = uniqueTitle('E2E po-flow')
    const createRes = await request.post(`${API}/api/v1/requests`, {
      headers: { Authorization: `Bearer ${empToken}` },
      data: { title, tax_rate: 0.18, lines: [{ item_name: 'E2E PO widget', quantity: 1, unit_price: 10_000 }] },
    })
    if (!createRes.ok()) throw new Error(`create failed: ${createRes.status()} ${await createRes.text()}`)
    const created = await createRes.json()
    approvedRequestId = created.id as number

    const submitRes = await request.post(`${API}/api/v1/requests/${approvedRequestId}/submit`, { headers: { Authorization: `Bearer ${empToken}` } })
    if (!submitRes.ok()) throw new Error(`submit failed: ${submitRes.status()} ${await submitRes.text()}`)

    const mgrToken = await apiLogin(request, s.managerEmail, s.password)
    const approveRes = await request.post(`${API}/api/v1/requests/${approvedRequestId}/approve`, { headers: { Authorization: `Bearer ${mgrToken}` }, data: {} })
    if (!approveRes.ok()) throw new Error(`approve failed: ${approveRes.status()} ${await approveRes.text()}`)

    // Grab an active vendor id for the PO modal
    const procToken = await apiLogin(request, s.procurementEmail, s.password)
    const vendorsRes = await request.get(`${API}/api/v1/vendors?status=active&limit=5`, { headers: { Authorization: `Bearer ${procToken}` } })
    if (!vendorsRes.ok()) throw new Error(`vendors fetch failed: ${vendorsRes.status()}`)
    const vendors = (await vendorsRes.json()).items as Array<{ id: number }>
    if (!vendors.length) throw new Error('no active vendors available')
    vendorId = vendors[0].id
  })

  test('create PO from approved request → fulfill it', async ({ page }) => {
    const s = loadState()
    await loginAs(page, s.procurementEmail, s.password)
    await expect(page).toHaveURL(/\/purchase-orders$/)

    await page.getByRole('button', { name: /new po/i }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
    await page.getByLabel('Fully approved request').selectOption(String(approvedRequestId))
    await page.getByLabel('Vendor').selectOption(String(vendorId))
    await page.getByRole('button', { name: /^create po$/i }).click()

    // New row appears with a Created badge + Fulfill button
    const row = page.locator('tr', { hasText: `#${approvedRequestId}` })
    await expect(row.first()).toBeVisible({ timeout: 20_000 })
    await expect(row.first().getByText('Created')).toBeVisible()
    await row.first().getByRole('button', { name: /fulfill/i }).click()
    await expect(row.first().getByText('Fulfilled')).toBeVisible({ timeout: 20_000 })
  })
})
