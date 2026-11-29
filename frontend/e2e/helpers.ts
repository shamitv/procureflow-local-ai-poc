import { readFileSync } from 'node:fs'
import path from 'node:path'
import { expect, type Page } from '@playwright/test'
import { fileURLToPath } from 'node:url'
const __dirname = path.dirname(fileURLToPath(import.meta.url))

export interface E2EState {
  suffix: string
  password: string
  deptId: number
  tinyDeptId: number
  managerEmail: string
  employeeEmail: string
  financeEmail: string
  procurementEmail: string
  tinyEmployeeEmail: string
  managerId: number
  employeeId: number
  financeId: number
  procurementId: number
  tinyEmployeeId: number
}

export function loadState(): E2EState {
  return JSON.parse(readFileSync(path.join(__dirname, '.e2e-state.json'), 'utf8')) as E2EState
}

export async function loginAs(page: Page, email: string, password: string) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: /sign in/i }).click()
  // Wait for redirect away from the login form
  await expect(page).not.toHaveURL(/\/login$/, { timeout: 20_000 })
}

export const uniqueTitle = (prefix: string) => `${prefix} ${Date.now().toString(36)}`

export async function createRequestViaUI(page: import('@playwright/test').Page, opts: { title: string; itemName: string; qty?: number; unitPrice: number }) {
  await page.goto('/requests/new')
  await page.getByLabel('Title').fill(opts.title)
  await page.getByLabel('Item name').fill(opts.itemName)
  if (opts.qty !== undefined) await page.getByLabel('Qty').fill(String(opts.qty))
  await page.getByLabel(/unit price/i).fill(String(opts.unitPrice))
  await page.getByRole('button', { name: /create draft request/i }).click()
  await expect(page).toHaveURL(/\/requests\/\d+$/)
}

export async function submitDraftAndConfirm(page: import('@playwright/test').Page) {
  await page.getByRole('button', { name: /submit for approval/i }).click()
  await page.getByRole('button', { name: /confirm submit/i }).click()
  await expect(page.locator('.badge', { hasText: 'Submitted' }).first()).toBeVisible()
}
