import { test, expect } from '@playwright/test'
import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { loadState, loginAs } from './helpers'
import { fileURLToPath } from 'node:url'
const __dirname = path.dirname(fileURLToPath(import.meta.url))

const OUT_DIR = path.resolve(__dirname, '..', '..', 'screenshots')
mkdirSync(OUT_DIR, { recursive: true })

async function shot(page: import('@playwright/test').Page, name: string) {
  await page.waitForLoadState('networkidle')
  await page.screenshot({ path: path.join(OUT_DIR, name) })
}

test.describe('Screenshot capture (visual inspection)', () => {
  test.use({ viewport: { width: 1440, height: 900 } })

  test('capture desktop + mobile screenshots', async ({ page }) => {
    const s = loadState()

    // Admin dashboard — light theme
    await loginAs(page, 'admin@procureflow.local', 'DemoPass123!')
    await expect(page.getByText('Total Requests')).toBeVisible({ timeout: 20_000 })
    await shot(page, 'admin-dashboard-light.png')

    // Employee requests list — dark theme
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.employeeEmail, s.password)
    await page.getByRole('button', { name: /toggle theme/i }).click()
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
    await page.goto('/requests')
    await shot(page, 'employee-requests-dark.png')

    // Manager approvals queue
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.managerEmail, s.password)
    await page.waitForLoadState('networkidle')
    await shot(page, 'manager-approvals.png')

    // Procurement POs
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.procurementEmail, s.password)
    await page.waitForLoadState('networkidle')
    await shot(page, 'procurement-pos.png')

    // Finance budget utilization — fresh login as finance approver, ensure light theme for contrast
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.financeEmail, s.password)
    const html = page.locator('html')
    if ((await html.getAttribute('data-theme')) === 'dark') {
      await page.getByRole('button', { name: /toggle theme/i }).click()
    }
    await expect(html).toHaveAttribute('data-theme', 'light')
    await page.getByRole('link', { name: /budget/i }).first().click()
    await page.waitForURL(/\/budget/)
    await shot(page, 'finance-budget.png')
  })

  test('capture mobile dashboard screenshot', async ({ page }) => {
    const s = loadState()
    await page.setViewportSize({ width: 390, height: 844 })
    await loginAs(page, s.employeeEmail, s.password)
    await expect(page.getByText('Total Requests')).toBeVisible({ timeout: 20_000 })
    await shot(page, 'mobile-dashboard.png')
  })
})
