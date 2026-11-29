import { test, expect } from '@playwright/test'
import { loadState, loginAs, createRequestViaUI, submitDraftAndConfirm, uniqueTitle } from './helpers'

test.describe('Multi-level approval flow (> ₹1L)', () => {
  test('employee creates + submits >₹1L request; manager approves → pending finance; finance approves → Fully Approved', async ({ page }) => {
    const s = loadState()
    const title = uniqueTitle('E2E multi-level')

    await loginAs(page, s.employeeEmail, s.password)
    // ₹1,20,000 subtotal + 18% tax ≈ ₹1,41,600 — above the single-level threshold
    await createRequestViaUI(page, { title, itemName: 'E2E server racks', qty: 1, unitPrice: 120_000 })
    await submitDraftAndConfirm(page)

    // Manager approval → pending_finance
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.managerEmail, s.password)
    const link = page.getByRole('link', { name: new RegExp(title) }).first()
    await expect(link).toBeVisible({ timeout: 20_000 })
    const card = link.locator('xpath=ancestor::section[1]')
    await card.getByRole('button', { name: /^approve$/i }).click()
    await expect(page.getByRole('link', { name: new RegExp(title) })).toHaveCount(0, { timeout: 20_000 })

    // Finance queue shows it; finance approves → fully approved
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.financeEmail, s.password)
    await expect(page).toHaveURL(/\/finance\/approvals$/)
    const finLink = page.getByRole('link', { name: new RegExp(title) }).first()
    await expect(finLink).toBeVisible({ timeout: 20_000 })
    const finCard = finLink.locator('xpath=ancestor::section[1]')
    await finCard.getByRole('button', { name: /^approve$/i }).click()
    await expect(page.getByRole('link', { name: new RegExp(title) })).toHaveCount(0, { timeout: 20_000 })

    // Employee sees the Fully Approved badge on the detail page
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.employeeEmail, s.password)
    await page.goto('/requests')
    await expect(page.getByRole('link', { name: new RegExp(title) }).first()).toBeVisible()
    await page.getByRole('link', { name: new RegExp(title) }).first().click()
    await expect(page.locator('.badge', { hasText: 'Fully Approved' }).first()).toBeVisible()
  })
})
