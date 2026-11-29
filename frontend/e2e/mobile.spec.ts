import { test, expect } from '@playwright/test'
import { loadState, loginAs } from './helpers'

test.use({ viewport: { width: 375, height: 812 } })

test.describe('Mobile viewport (375px)', () => {
  test('bottom nav visible, no horizontal overflow, navigation works', async ({ page }) => {
    const s = loadState()
    await loginAs(page, s.employeeEmail, s.password)
    await expect(page.locator('.bottom-nav')).toBeVisible()
    // No horizontal scrollbar
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    expect(overflow).toBeLessThanOrEqual(1)
    // Bottom nav link navigates
    await page.locator('.bottom-nav a', { hasText: /requests/i }).first().click()
    await expect(page).toHaveURL(/\/requests$/)
  })
})
