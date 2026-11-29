import { test, expect } from '@playwright/test'
import { loadState, loginAs } from './helpers'

test.describe('Authentication & navigation', () => {
  test('unauthenticated visit to /dashboard redirects to /login', async ({ page }) => {
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/login$/)
  })

  test('employee login lands on dashboard with employee nav only', async ({ page }) => {
    const s = loadState()
    await loginAs(page, s.employeeEmail, s.password)
    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(page.getByRole('link', { name: /new request/i }).first()).toBeVisible()
    await expect(page.getByRole('link', { name: /^users$/i })).toHaveCount(0)
    await expect(page.getByRole('link', { name: /audit log/i })).toHaveCount(0)
  })

  test('admin login sees admin navigation items', async ({ page }) => {
    await loginAs(page, 'admin@procureflow.local', 'DemoPass123!')
    await expect(page.getByRole('link', { name: /audit log/i }).first()).toBeVisible()
    await expect(page.getByRole('link', { name: /system health/i }).first()).toBeVisible()
    await expect(page.getByRole('link', { name: /departments/i }).first()).toBeVisible()
  })

  test('wrong password shows an error banner', async ({ page }) => {
    const s = loadState()
    await page.goto('/login')
    await page.getByLabel('Email').fill(s.employeeEmail)
    await page.getByLabel('Password').fill('WrongPass123!')
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page.getByRole('alert')).toContainText(/invalid email or password/i, { timeout: 15_000 })
  })

  test('logout returns to login and clears the session', async ({ page }) => {
    const s = loadState()
    await loginAs(page, s.employeeEmail, s.password)
    await page.getByRole('button', { name: /sign out/i }).click()
    await expect(page).toHaveURL(/\/login$/)
    await page.goto('/dashboard')
    await expect(page).toHaveURL(/\/login$/)
  })
})
