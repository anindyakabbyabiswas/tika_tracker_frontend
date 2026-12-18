import { expect, type Page } from '@playwright/test'

export const PASSWORD = 'Tika@2026'
export const API = process.env.E2E_API_URL ?? 'http://localhost:8001'

/** Sign in to one portal with a seeded demo account (demo mode only). */
export async function signIn(page: Page, screen: string, phone: string) {
  await page.goto(`/#${screen}`)
  await page.getByLabel('Mobile number').fill(phone)
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.getByRole('button', { name: /^Sign in$/ }).click()
  await expect(page.getByLabel('Mobile number')).toHaveCount(0)
}

export async function setTheme(page: Page, theme: 'light' | 'dark') {
  await page.addInitScript(t => { try { localStorage.setItem('tika-theme', t) } catch { /* ignore */ } }, theme)
}

/** A short unique suffix so repeated runs never collide with earlier rows. */
export const tag = () => Date.now().toString(36).slice(-5)
