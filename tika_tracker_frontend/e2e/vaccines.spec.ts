import { expect, test } from '@playwright/test'
import { API, PASSWORD, signIn } from './helpers'

// Family > Vaccines (FR-MYV-01, FR-PRC-07, FR-MYV-02/03): browse the approved catalogue, read the reference prices
// with their notice, and keep a plan entry. A doctor approves one vaccine through the API first and returns it after.
const DOCTOR = '01700000303', RINA = '01700000001'
const shots = process.env.E2E_SHOTS

test('family browses an approved vaccine, sees prices with a notice and saves a plan entry', async ({ page, request }) => {
  const login = await request.post(`${API}/auth/login`, { data: { phone: DOCTOR, password: PASSWORD, panel: 'admin' } })
  expect(login.status()).toBe(200)
  const token = (await login.json()).token
  const auth = { Authorization: `Bearer ${token}` }
  const approve = await request.post(`${API}/admin/catalogue/vaccines/HEPB/approve`, { headers: auth, data: {} })
  expect([200, 409]).toContain(approve.status())
  try {
    await page.setViewportSize({ width: 360, height: 800 })
    await signIn(page, 'family', RINA)
    await page.locator('.bottom-nav').getByRole('button', { name: 'Home' }).click()
    await page.getByRole('button', { name: /Vaccine catalogue/ }).first().click()
    await expect(page.getByRole('heading', { name: 'Vaccine catalogue' })).toBeVisible()
    await page.getByLabel('Search by vaccine or disease').fill('hepatitis b')
    await page.getByRole('button', { name: /Open: Hepatitis B/ }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByRole('heading', { name: 'Reference prices' })).toBeVisible()
    await expect(dialog.getByText(/not what a clinic charges/i)).toBeVisible()
    if (shots) await page.screenshot({ path: `${shots}/family-vaccine-detail.png` })
    await dialog.getByLabel('My plan for this vaccine').selectOption('planned')
    await dialog.getByRole('button', { name: 'Save to plan' }).click()
    await expect(dialog.getByText('Currently: Planned')).toBeVisible()
    await dialog.getByRole('button', { name: 'Remove from plan' }).click()
    await expect(dialog.getByText(/Currently:/)).toHaveCount(0)
    const wide = await page.evaluate(() => [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > window.innerWidth + 1).slice(0, 5).map(e => e.tagName + '.' + e.className))
    expect(wide).toEqual([])
  } finally {
    if (approve.status() === 200) {
      await request.post(`${API}/admin/catalogue/vaccines/HEPB/return`, { headers: auth, data: { reason: 'e2e cleanup' } })
    }
  }
})
