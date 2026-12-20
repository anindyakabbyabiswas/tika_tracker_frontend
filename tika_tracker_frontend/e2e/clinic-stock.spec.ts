import { expect, test } from '@playwright/test'
import { signIn } from './helpers'

// Clinic stock and giving a dose from stock (FR-INV-01..04, FR-CVM-05).
const CLINIC = '01700000100'
const shots = process.env.E2E_SHOTS

test('nurse gives Rafi his rabies dose from the earliest-expiring lot; stock drops by one', async ({ page }) => {
  await signIn(page, 'clinic', CLINIC)
  await page.getByRole('button', { name: 'Stock', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Vaccine stock' })).toBeVisible()
  const verorab = page.getByRole('row', { name: /DEMO-VRB-0412/ })
  const before = Number(await verorab.getByRole('cell').nth(3).innerText())
  await expect(page.getByRole('row', { name: /DEMO-RBV-0071/ }).getByText('Expired: do not use')).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/clinic-stock.png`, fullPage: true })

  await page.getByRole('button', { name: 'Dashboard', exact: true }).click()
  await page.getByRole('button', { name: 'Scan patient QR' }).click()
  await page.getByRole('button', { name: 'Use sample card (Rafi)' }).click()
  const lot = page.getByLabel('Vial given (lot)')
  await expect(lot).toContainText('DEMO-VRB-0412')
  await expect(lot.locator('option').first()).toContainText('Verorab')     // FEFO: earliest expiry first
  await expect(lot).not.toContainText('DEMO-RBV-0071')                    // expired lot never offered
  await page.getByLabel('Route').selectOption('IM')
  await page.getByLabel('Site').selectOption('left_arm')
  if (shots) await page.screenshot({ path: `${shots}/clinic-give.png` })
  await page.getByRole('button', { name: /Confirm/ }).last().click()
  await expect(page.getByRole('dialog')).toHaveCount(0)

  await page.getByRole('button', { name: 'Stock', exact: true }).click()
  await expect(page.getByRole('row', { name: /DEMO-VRB-0412/ }).getByRole('cell').nth(3)).toHaveText(String(before - 1))
})
