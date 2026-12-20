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
  await expect(page.getByRole('heading', { name: 'Dose given today?' })).toBeVisible()
  await expect(page.locator('#cf-dose, #cf-other')).toBeVisible()
  test.skip(await page.getByLabel('Vaccine to give').isVisible(), "Rafi's rabies dose 3 is already given: reseed the local database first")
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

test('clinic gives a vaccine outside the schedule to a new walk-in, from stock', async ({ page }) => {
  const t = Date.now().toString().slice(-6)
  await signIn(page, 'clinic', CLINIC)
  await page.getByRole('button', { name: 'Patients', exact: true }).click()
  await page.getByRole('button', { name: 'Register patient' }).click()
  const d = page.getByRole('dialog')
  await d.getByLabel('Name in English').fill(`Walkin Test ${t}`)
  await d.getByLabel('Name in Bangla').fill(`ওয়াকইন ${t}`)
  const n = Math.floor(Date.now() / 1000)   // a birth date of its own per run, so no earlier walk-in is a near match
  await d.getByLabel('Date of birth').fill(`${1980 + (n % 20)}-${String(1 + Math.floor(n / 40) % 12).padStart(2, '0')}-${String(1 + Math.floor(n / 480) % 28).padStart(2, '0')}`)
  await d.getByLabel(/^Mobile/).fill(`0179${t.padStart(7, '1')}`)
  await d.getByRole('checkbox').check()
  await d.getByRole('button', { name: 'Register patient' }).click()

  // Straight into "give a vaccine": no schedule dose picked, so choose another vaccine from the catalogue.
  await expect(page.getByRole('heading', { name: 'Dose given today?' })).toBeVisible()
  await page.getByRole('button', { name: 'Another vaccine' }).click()
  await expect(page.getByLabel('Vaccine to give')).toContainText('Influenza vaccine · we offer this')
  await page.getByLabel('Vaccine to give').selectOption('FLU')
  const lot = page.getByLabel('Vial given (lot)')
  await expect(lot).toContainText('DEMO-FLU-0915')
  await expect(page.getByLabel('Dose number')).toHaveValue('1')
  await page.getByLabel('Route').selectOption('IM')
  if (shots) await page.screenshot({ path: `${shots}/clinic-give-other.png` })
  await page.getByRole('button', { name: /Confirm dose given/ }).click()
  await expect(page.getByRole('heading', { name: 'Dose given today?' })).toHaveCount(0)

  // Typhoid conjugate (not in the schedule) for the same patient from the row button; no stock, so not from stock.
  const row = page.getByRole('row', { name: new RegExp(`Walkin Test ${t}`) })
  await row.getByRole('button', { name: /^Give vaccine/ }).click()
  await page.getByRole('button', { name: 'Another vaccine' }).click()
  await page.getByLabel('Vaccine to give').selectOption('TCV')
  await expect(page.getByLabel('Vial given (lot)')).toHaveValue('')
  await page.getByRole('button', { name: /Confirm dose given/ }).click()
  await expect(page.getByRole('heading', { name: 'Dose given today?' })).toHaveCount(0)
})
