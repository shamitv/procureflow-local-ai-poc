import { test, expect } from '@playwright/test'
import { loadState, loginAs, createRequestViaUI, submitDraftAndConfirm, uniqueTitle } from './helpers'

test.describe('Single-level approval flow (≤ ₹1L)', () => {
  test('employee creates and submits; manager approves → Fully Approved', async ({ page }) => {
    const s = loadState()
    const title = uniqueTitle('E2E single-level')

    // Employee: create + submit a ≤₹1L request
    await loginAs(page, s.employeeEmail, s.password)
    await createRequestViaUI(page, { title, itemName: 'E2E office supplies', qty: 1, unitPrice: 50_000 })
    await submitDraftAndConfirm(page)

    // Manager: sees the request in the queue and approves it
    await page.getByRole('button', { name: /sign out/i }).click()
    await expect(page).toHaveURL(/\/login$/)
    await loginAs(page, s.managerEmail, s.password)
    await expect(page).toHaveURL(/\/approvals$/)

    const link = page.getByRole('link', { name: new RegExp(title) }).first()
    await expect(link).toBeVisible({ timeout: 20_000 })
    const card = link.locator('xpath=ancestor::section[1]')
    await card.getByRole('button', { name: /^approve$/i }).click()

    // Approved → leaves the manager queue (invalidate + refetch)
    await expect(page.getByRole('link', { name: new RegExp(title) })).toHaveCount(0, { timeout: 20_000 })

    // Employee views detail → Fully Approved
    await page.getByRole('button', { name: /sign out/i }).click()
    await loginAs(page, s.employeeEmail, s.password)
    await page.goto(`/requests?status=fully_approved`)
    await expect(page.getByRole('link', { name: new RegExp(title) }).first()).toBeVisible()
  })
})
