import { test, expect } from '@playwright/test'
import { loadState, loginAs } from './helpers'

test.describe('Session persistence across reload', () => {
  test('reload restores the session via /auth/me; sign out clears it', async ({ page }) => {
    const s = loadState()
    await loginAs(page, s.employeeEmail, s.password)
    await expect(page.getByText('E2E Employee')).toBeVisible()
    await page.reload()
    // Session restored without re-login
    await expect(page.getByText('E2E Employee')).toBeVisible({ timeout: 20_000 })
    await expect(page).not.toHaveURL(/\/login$/)
    // Sign out → reload → stays logged out
    await page.getByRole('button', { name: /sign out/i }).click()
    await expect(page).toHaveURL(/\/login$/)
    await page.reload()
    await expect(page).toHaveURL(/\/login$/)
  })
})
