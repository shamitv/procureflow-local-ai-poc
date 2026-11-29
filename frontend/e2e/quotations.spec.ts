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

    // Simulated unavailability → warning banner with the failure reason
    await page.getByLabel('Simulate failure').selectOption('unavailable')
    await page.getByRole('button', { name: /^fetch quote$/i }).click()
    await expect(page.getByText(/Supplier unavailable|failed attempt/i)).toBeVisible({ timeout: 30_000 })
  })
})
