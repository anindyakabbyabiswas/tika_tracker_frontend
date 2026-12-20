import { expect, test } from '@playwright/test'
import { signIn, tag } from './helpers'

// Admin > Vaccine prices (SRS 3.15.6, FR-PRC-01..04).
const FINANCE = '01700000302', CONTENT = '01700000303', VERIFY = '01700000301'
const shots = process.env.E2E_SHOTS

test('finance officer reviews reference prices: gaps, pooled rows locked, add + verify + withdraw', async ({ page }) => {
  await signIn(page, 'admin', FINANCE)
  await page.getByRole('button', { name: 'Vaccine prices' }).click()
  await expect(page.getByText('REFERENCE PRICES (BDT)')).toBeVisible()
  const rota = page.getByRole('row', { name: /Rotavirus vaccine/ })
  await expect(rota.getByText('Observed, not verified')).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/pricing-overview.png`, fullPage: true })

  await page.getByRole('button', { name: 'No observation', exact: true }).click()
  await expect(page.getByRole('row', { name: /Dengue vaccine/ }).getByText('Not researched')).toBeVisible()
  await expect(page.getByRole('row', { name: /Rotavirus vaccine/ })).toHaveCount(0)
  await page.getByRole('button', { name: 'All', exact: true }).click()

  await page.getByRole('row', { name: /Rotavirus vaccine/ }).getByRole('button', { name: 'Open' }).click()
  const rotarix = page.getByRole('row', { name: /Rotarix/ })
  await expect(rotarix.getByText('Tk 3,399 – 3,999').or(rotarix.getByText(/3,?399/))).toBeVisible()
  await expect(rotarix.getByText('Pooled, provider not recorded')).toBeVisible()
  await expect(rotarix.getByRole('button', { name: 'Verify' })).toBeDisabled()
  if (shots) await page.screenshot({ path: `${shots}/pricing-detail.png`, fullPage: true })

  const brand = `Rotarix e2e ${tag()}`
  await page.getByRole('button', { name: 'Add observation' }).click()
  await page.getByLabel('Brand as listed').fill(brand)
  await page.getByLabel('Lowest (Tk)').fill('3999')
  await page.getByLabel('Price source').selectOption({ label: 'Arogga' })
  if (shots) await page.screenshot({ path: `${shots}/pricing-add.png` })
  await page.getByRole('button', { name: 'Save observation' }).click()
  await expect(page.getByText('Observation added')).toBeVisible()

  const mine = page.getByRole('row', { name: new RegExp(brand) })
  await expect(mine.getByText('Unverified')).toBeVisible()
  await mine.getByRole('button', { name: 'Verify' }).click()
  await expect(mine.getByText('Verified', { exact: true })).toBeVisible()
  await expect(page.getByText('Verified price')).toBeVisible()

  // Clean up for the next run: withdrawn stays in history, and the vaccine goes back to "observed, not verified".
  await mine.getByRole('button', { name: 'Withdraw' }).click()
  await page.getByLabel('Reason (shown in the log)').fill('e2e clean-up')
  await page.getByRole('dialog').getByRole('button', { name: 'Withdraw' }).click()
  await expect(mine.getByText('Withdrawn')).toBeVisible()
  await expect(page.getByText('Observed, not verified').first()).toBeVisible()
})

test('content reviewer sees the prices tab; the verification officer does not', async ({ page, browser }) => {
  await signIn(page, 'admin', CONTENT)
  await expect(page.getByRole('button', { name: 'Vaccine prices' })).toBeVisible()
  const other = await browser.newPage()
  await signIn(other, 'admin', VERIFY)
  await expect(other.getByRole('button', { name: 'Organisations' })).toBeVisible()
  await expect(other.getByRole('button', { name: 'Vaccine prices' })).toHaveCount(0)
  await other.close()
})

test('prices tab fits a 360 px screen', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 })
  await signIn(page, 'admin', FINANCE)
  await page.getByRole('button', { name: 'Vaccine prices' }).click()
  await expect(page.getByText('REFERENCE PRICES (BDT)')).toBeVisible()
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  expect(overflow).toBeLessThanOrEqual(1)
  if (shots) await page.screenshot({ path: `${shots}/pricing-360.png`, fullPage: true })
})
