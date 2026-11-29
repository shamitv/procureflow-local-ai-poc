import { test, expect } from '@playwright/test'
import { loadState, loginAs, createRequestViaUI, uniqueTitle } from './helpers'

test.describe('Budget enforcement', () => {
  test('submitting a request that exceeds the department budget is blocked with an error banner', async ({ page }) => {
    const s = loadState()
    // Tiny dept allocated ₹1,000 — submit ₹50,000 → must fail server-side
    await loginAs(page, s.tinyEmployeeEmail, s.password)
    await createRequestViaUI(page, { title: uniqueTitle('E2E over-budget'), itemName: 'E2E too expensive', qty: 1, unitPrice: 50_000 })
    await page.getByRole('button', { name: /submit for approval/i }).click()
    await page.getByRole('button', { name: /confirm submit/i }).click()
    await expect(page.getByRole('alert')).toContainText(/insufficient budget/i, { timeout: 20_000 })
  })
})
