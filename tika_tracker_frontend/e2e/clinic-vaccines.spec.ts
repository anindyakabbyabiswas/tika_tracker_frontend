import { expect, test } from '@playwright/test'
import { signIn } from './helpers'

// Clinic > Vaccines (FR-CVM-01/02, FR-PRC-05/06): own price beside the read-only reference range, with history.
const CLINIC = '01700000100'
const shots = process.env.E2E_SHOTS

test('clinic offers a vaccine at its own price, sees the reference range and the price history', async ({ page }) => {
  await signIn(page, 'clinic', CLINIC)
  await page.getByRole('button', { name: 'Vaccines', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Vaccines you offer' })).toBeVisible()
  const row = page.getByRole('row', { name: /Rotavirus vaccine/ })
  await expect(row.getByText(/Observations: 3 · verified: 0/)).toBeVisible()

  await row.getByRole('button', { name: /^(Offer|Edit): Rotavirus vaccine/ }).click()
  const price = String(3000 + Math.floor(Math.random() * 900))
  await page.getByLabel('Vaccine price (Tk)').fill(price)
  await page.getByLabel('Administration fee (Tk)').fill('100')
  await page.getByRole('button', { name: 'Save offer' }).click()
  await expect(page.getByText('Offer saved')).toBeVisible()
  await expect(row.getByText(`৳${Number(price).toLocaleString('en-IN')}`)).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/clinic-vaccines.png`, fullPage: true })

  await row.getByRole('button', { name: /Price history: Rotavirus vaccine/ }).click()
  await expect(page.getByRole('dialog').getByText(`৳${Number(price).toLocaleString('en-IN')}`).first()).toBeVisible()
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).last().click()

  await page.getByRole('button', { name: 'Offered', exact: true }).click()
  await expect(page.getByRole('row', { name: /Dengue vaccine/ })).toHaveCount(0)
})

test('clinic vaccines page fits a 360px phone', async ({ page }) => {
  // The clinic portal's top navigation is desktop-only (existing design); open the page, then check it at 360px.
  await signIn(page, 'clinic', CLINIC)
  await page.getByRole('button', { name: 'Vaccines', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Vaccines you offer' })).toBeVisible()
  await page.setViewportSize({ width: 360, height: 780 })
  if (shots) await page.screenshot({ path: `${shots}/clinic-vaccines-360.png`, fullPage: false })
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  expect(overflow).toBeLessThanOrEqual(0)
})
