import { test, expect } from '@playwright/test'
import { loadState, loginAs } from './helpers'

test.describe('Supplier quotations', () => {
  test('fetch quote succeeds; simulated failure surfaces a logged warning banner', async ({ page }) => {
    const s = loadState()
    await loginAs(page, s.procurementEmail, s.password)
    await page.goto('/quotations')

    // Successful fetch
    await page.getByLabel('Vendor').selectOption({ index: 1 })
    await page.getByLabel('Item description').fill('E2E quotation widget')
    await page.getByRole('button', { name: /^fetch quote$/i }).click()
    await expect(page.getByText(/Quote received/)).toBeVisible({ timeout: 30_000 })

    // Simulated unavailability → warning banner with the failure reason.
    // The simulate control is hidden unless the app was built with VITE_ENABLE_TEST_HOOKS=true
    // (and the backend runs with ENABLE_TEST_HOOKS=true) — skip honestly otherwise.
    const simulate = page.getByLabel('Simulate failure')
    if ((await simulate.count()) === 0) {
      test.skip(true, 'simulate hooks disabled on this build/backend — restart with VITE_ENABLE_TEST_HOOKS=true + ENABLE_TEST_HOOKS=true for full coverage')
      return
    }
    await simulate.selectOption('unavailable')
    await page.getByRole('button', { name: /^fetch quote$/i }).click()
    await expect(page.getByText(/Supplier unavailable|failed attempt/i)).toBeVisible({ timeout: 30_000 })
  })
})
