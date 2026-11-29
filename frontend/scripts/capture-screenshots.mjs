#!/usr/bin/env node
/**
 * Capture user-guide screenshots from the LIVE app into docs/images/.
 * Not part of the Playwright test suite — run manually after services are up:
 *   node scripts/capture-screenshots.mjs
 * Requires: backend :8100 · mock supplier :8102 · frontend dev server :5173
 */
import { chromium } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { mkdirSync } from 'node:fs'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const OUT = path.resolve(__dirname, '..', '..', 'docs', 'images')
mkdirSync(OUT, { recursive: true })

const BASE = process.env.FRONTEND_BASE_URL ?? 'http://127.0.0.1:5173'
const API = process.env.BACKEND_API_URL ?? 'http://127.0.0.1:8100'
const DEMO_PASSWORD = 'DemoPass123!'
const ADMIN = 'admin@procureflow.local'
const EMPLOYEE = 'emp1@procureflow.local'
const MANAGER = 'manager-eng@procureflow.local'
const FINANCE = 'finance@procureflow.local'
const PROCUREMENT = 'proc@procureflow.local'

const results = [] // {name, ok, error?}

async function ensureLightTheme(page) {
  const theme = await page.locator('html').getAttribute('data-theme')
  if (theme === 'dark') {
    await page.getByRole('button', { name: /toggle theme/i }).click()
    await page.waitForTimeout(300)
  }
}

async function loginAs(page, email) {
  await page.goto(`${BASE}/login`)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(DEMO_PASSWORD)
  await page.getByRole('button', { name: /sign in/i }).click()
  await page.waitForFunction(() => !location.pathname.endsWith('/login'), null, { timeout: 20000 })
}

async function signOut(page) {
  const btn = page.getByRole('button', { name: /sign out/i })
  if (await btn.count() && await btn.first().isVisible().catch(() => false)) {
    await btn.first().click()
    await page.waitForFunction(() => location.pathname.endsWith('/login'), null, { timeout: 15000 }).catch(() => {})
  }
}

async function shoot(page, name) {
  await page.waitForLoadState('networkidle')
  await ensureLightTheme(page)
  await page.waitForTimeout(400)
  await page.screenshot({ path: path.join(OUT, name) })
}

// Fetch a fully-approved request id as the employee via the live API (for the detail shot)
async function fetchEmployeeRequestId() {
  const login = await fetch(`${API}/api/v1/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: EMPLOYEE, password: DEMO_PASSWORD }),
  })
  const { access_token } = await login.json()
  for (const status of ['fully_approved', 'fulfilled', 'submitted']) {
    const r = await fetch(`${API}/api/v1/requests?status=${status}&limit=3`, { headers: { Authorization: `Bearer ${access_token}` } })
    if (r.ok) {
      const d = await r.json()
      if (d?.items?.length) return d.items[0].id
    }
  }
  return null
}

const browser = await chromium.launch()
try {
  // ---- Desktop pass (1440x900, light theme) ----
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await ctx.newPage()

  async function step(name, fn) {
    try {
      await fn()
      results.push({ name, ok: true })
      console.log(`  ✓ ${name}`)
    } catch (e) {
      results.push({ name, ok: false, error: String(e).slice(0, 300) })
      console.error(`  ✗ ${name}: ${String(e).slice(0, 200)}`)
    }
  }

  await step('login-page', async () => {
    await page.goto(`${BASE}/login`)
    await page.waitForLoadState('networkidle')
    await shoot(page, 'login-page.png')
  })

  await step('admin-dashboard', async () => {
    await loginAs(page, ADMIN)
    await page.getByRole('link', { name: /^dashboard$/i }).first().click().catch(() => {})
    await page.waitForURL(/\/dashboard/, { timeout: 15000 })
    await shoot(page, 'admin-dashboard.png')
  })

  await step('employee-requests', async () => {
    await signOut(page)
    await loginAs(page, EMPLOYEE)
    await page.getByRole('link', { name: /^requests$/i }).first().click().catch(() => {})
    await page.waitForURL(/\/requests/, { timeout: 15000 })
    await shoot(page, 'employee-requests.png')
  })

  await step('new-request-form', async () => {
    await page.goto(`${BASE}/requests/new`)
    await page.waitForLoadState('networkidle')
    await shoot(page, 'new-request-form.png')
  })

  const reqId = await fetchEmployeeRequestId().catch(() => null)
  await step('request-detail', async () => {
    if (!reqId) throw new Error('no employee request found via API')
    await page.goto(`${BASE}/requests/${reqId}`)
    await page.waitForLoadState('networkidle')
    await shoot(page, 'request-detail.png')
  })

  await step('manager-approvals', async () => {
    await signOut(page)
    await loginAs(page, MANAGER)
    await page.getByRole('link', { name: /^approvals$/i }).first().click().catch(() => {})
    await page.waitForURL(/\/approvals/, { timeout: 15000 })
    await shoot(page, 'manager-approvals.png')
  })

  await step('finance-budget', async () => {
    await signOut(page)
    await loginAs(page, FINANCE)
    await page.getByRole('link', { name: /^budget$/i }).first().click().catch(() => {})
    await page.waitForURL(/\/budget/, { timeout: 15000 })
    await shoot(page, 'finance-budget.png')
  })

  await step('procurement-pos', async () => {
    await signOut(page)
    await loginAs(page, PROCUREMENT)
    await page.getByRole('link', { name: /purchase orders/i }).first().click().catch(() => {})
    await page.waitForURL(/\/purchase-orders/, { timeout: 15000 })
    await shoot(page, 'procurement-pos.png')
  })

  await step('vendors', async () => {
    await page.goto(`${BASE}/vendors`)
    await page.waitForLoadState('networkidle')
    await shoot(page, 'vendors.png')
  })

  await step('quotations', async () => {
    await page.goto(`${BASE}/quotations`)
    await page.waitForLoadState('networkidle')
    await shoot(page, 'quotations.png')
  })

  await step('admin-users', async () => {
    await signOut(page)
    await loginAs(page, ADMIN)
    await page.getByRole('link', { name: /^users$/i }).first().click().catch(() => {})
    await page.waitForURL(/\/admin\/users/, { timeout: 15000 })
    await shoot(page, 'admin-users.png')
  })

  await step('audit-log', async () => {
    await page.goto(`${BASE}/admin/audit`)
    await page.waitForLoadState('networkidle')
    await shoot(page, 'audit-log.png')
  })

  await step('system-health', async () => {
    await page.goto(`${BASE}/admin/system`)
    await page.waitForLoadState('networkidle')
    await shoot(page, 'system-health.png')
  })

  await ctx.close()

  // ---- Mobile pass (390x844) ----
  const mctx = await browser.newContext({ viewport: { width: 390, height: 844 } })
  const mpage = await mctx.newPage()

  async function mstep(name, fn) {
    try {
      await fn()
      results.push({ name, ok: true })
      console.log(`  ✓ ${name}`)
    } catch (e) {
      results.push({ name, ok: false, error: String(e).slice(0, 300) })
      console.error(`  ✗ ${name}: ${String(e).slice(0, 200)}`)
    }
  }

  await mstep('mobile-dashboard', async () => {
    await loginAs(mpage, EMPLOYEE)
    await mpage.getByRole('link', { name: /^dashboard$/i }).first().click().catch(() => {})
    await mpage.waitForURL(/\/dashboard/, { timeout: 15000 })
    await shoot(mpage, 'mobile-dashboard.png')
  })

  await mctx.close()
} finally {
  await browser.close()
}

const failed = results.filter(r => !r.ok)
console.log(`\nCaptured ${results.length - failed.length}/${results.length} screenshots into ${OUT}`)
if (failed.length) {
  for (const f of failed) console.error(`FAILED: ${f.name} — ${f.error}`)
  process.exit(1)
}
