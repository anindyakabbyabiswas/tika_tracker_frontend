import { expect, test } from '@playwright/test'
import { signIn } from './helpers'

// Admin > Catalogue review (FR-CAT): the doctor approves a draft that has facts and sources, then returns it.
const DOCTOR = '01700000303', FINANCE = '01700000302'
const shots = process.env.E2E_SHOTS

test('doctor reviews the catalogue: a name-only draft cannot be approved, a sourced one can', async ({ page }) => {
  await signIn(page, 'admin', DOCTOR)
  await page.getByRole('button', { name: 'Catalogue review' }).click()
  await expect(page.getByText('CATALOGUE REVIEW')).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/catalogue-review.png`, fullPage: true })

  await page.getByRole('row', { name: /Rotavirus vaccine/ }).getByRole('button', { name: 'Review' }).click()
  await expect(page.getByRole('button', { name: 'Approve', exact: true })).toBeDisabled()
  await expect(page.getByText(/Cannot approve yet/)).toBeVisible()
  await page.getByRole('button', { name: 'Close' }).click()

  const row = page.getByRole('row', { name: /Hepatitis B vaccine/ })
  await row.getByRole('button', { name: 'Review' }).click()
  await expect(page.getByText('Why it is given')).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/catalogue-review-detail.png` })
  await page.getByRole('button', { name: 'Approve', exact: true }).click()
  await expect(page.getByText(/Approved: now visible/)).toBeVisible()

  await page.getByRole('button', { name: 'Approved', exact: true }).click()
  const approved = page.getByRole('row', { name: /Hepatitis B vaccine/ })
  await expect(approved).toBeVisible()
  await approved.getByRole('button', { name: 'Review' }).click()
  await page.getByRole('button', { name: 'Return to editor' }).click()
  await page.getByLabel('Reason').fill('e2e cleanup: back to draft')
  await page.getByRole('button', { name: 'Return to editor' }).last().click()
  await expect(page.getByText('Returned to draft')).toBeVisible()
})

test('finance officer does not see the catalogue tab', async ({ page }) => {
  await signIn(page, 'admin', FINANCE)
  await expect(page.getByRole('button', { name: 'Catalogue review' })).toHaveCount(0)
})

test('catalogue review fits a 360 px phone', async ({ page }) => {
  await signIn(page, 'admin', DOCTOR)
  await page.getByRole('button', { name: 'Catalogue review' }).click()
  await expect(page.getByText('CATALOGUE REVIEW')).toBeVisible()
  await page.setViewportSize({ width: 360, height: 780 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
})
