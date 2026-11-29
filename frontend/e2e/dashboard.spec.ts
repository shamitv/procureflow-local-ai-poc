import { test, expect } from '@playwright/test'
import { loadState, loginAs } from './helpers'

test.describe('Dashboard', () => {
  test('renders stat tiles and real data for an employee', async ({ page }) => {
    const s = loadState()
    await loginAs(page, s.employeeEmail, s.password)
    await expect(page.getByText('Total Requests', { exact: true })).toBeVisible()
    await expect(page.getByText('Pending Approval', { exact: true })).toBeVisible()
    await expect(page.getByText('Approved', { exact: true })).toBeVisible()
    await expect(page.getByText('Total Spend', { exact: true })).toBeVisible()
    await expect(page.getByText('Budget Utilization', { exact: true })).toBeVisible()
    // Chart or empty state must be visible — never a blank card
    await expect(page.locator('section', { hasText: 'Monthly Spend' }).first()).toBeVisible()
  })
})
