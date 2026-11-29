import { test, expect } from '@playwright/test'
import { loadState, loginAs, createRequestViaUI, submitDraftAndConfirm, uniqueTitle } from './helpers'

test.describe('Rejection releases reservation', () => {
  test('manager rejects with a reason; detail shows Rejected + reason', async ({ page }) => {
    const s = loadState()
    const title = uniqueTitle('E2E reject-me')

    await loginAs(page, s.employeeEmail, s.password)
    await createRequestViaUI(page, { title, itemName: 'E2E questionable spend', qty: 1, unitPrice: 8_000 })
    await submitDraftAndConfirm(page)

    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.managerEmail, s.password)
    const link = page.getByRole('link', { name: new RegExp(title) }).first()
    await expect(link).toBeVisible({ timeout: 20_000 })
    const card = link.locator('xpath=ancestor::section[1]')
    await card.getByRole('button', { name: /^reject$/i }).click()
    await page.getByLabel('Reason for rejection').fill('Budget not justified — please resubmit with better justification')
    await page.getByRole('button', { name: /confirm rejection/i }).click()
    await expect(page.getByRole('link', { name: new RegExp(title) })).toHaveCount(0, { timeout: 20_000 })

    // Employee views the detail → Rejected badge + reason banner
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.employeeEmail, s.password)
    await page.goto('/requests')
    await page.getByRole('link', { name: new RegExp(title) }).first().click()
    await expect(page.locator('.badge', { hasText: 'Rejected' }).first()).toBeVisible()
    await expect(page.locator('div[role="note"]', { hasText: /Budget not justified/ })).toBeVisible()
  })
})
