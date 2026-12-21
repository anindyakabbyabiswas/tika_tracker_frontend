import { expect, test } from '@playwright/test'
import { signIn } from './helpers'

// My vaccinations, Find a clinic, booking, the history PDF, and the clinic's side (FR-MYV-04/06/07, FR-APT-01, FR-CVM-04).
const shots = process.env.E2E_SHOTS
test.describe.configure({ mode: 'serial' })

test('family: My vaccinations, find a clinic, book, download the PDF', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1000 })
  await signIn(page, 'family', '01700000001')
  await page.locator('.top-nav').getByRole('button', { name: 'Home' }).click()
  const loaded = page.waitForResponse(r => r.url().includes('/me/appointments'))
  await page.getByRole('button', { name: /^My vaccinations/ }).click()
  await expect(page.getByRole('heading', { name: 'My vaccinations', level: 1 })).toBeVisible()
  await page.getByLabel('Person', { exact: true }).selectOption({ label: 'Rafi Akter' })
  await loaded

  // Start clean: earlier runs may have left an open booking (one open booking per person and vaccine).
  for (let i = 0; i < 3; i++) {
    await page.waitForTimeout(400)
    const cancel = page.getByRole('button', { name: 'Cancel booking' })
    if (await cancel.count() === 0) break
    await cancel.first().click()
    await expect(page.getByText('Booking cancelled')).toBeVisible()
  }

  await expect(page.getByText('Recommended by the national schedule')).toBeVisible()
  await expect(page.getByText('Progress by vaccine')).toBeVisible()
  await expect(page.getByText(/Every dose, in order/)).toBeVisible()
  const rabies = page.locator('.rec-row', { hasText: 'Rabies' }).first()
  await expect(rabies).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/my-vaccinations.png`, fullPage: true })

  await rabies.getByRole('button', { name: 'Find a clinic' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByText('Mugda Ward 7 Clinic')).toBeVisible()
  await expect(dialog.getByText('Mugda General Hospital')).toBeVisible()
  await expect(dialog.getByText('৳380').first()).toBeVisible()
  await expect(dialog.getByText('In stock').first()).toBeVisible()
  await expect(dialog.getByText(/\d+ (units|vials|doses) left/)).toHaveCount(0)   // never a quantity
  if (shots) await page.screenshot({ path: `${shots}/find-clinic.png` })

  await dialog.locator('li', { hasText: 'Mugda Ward 7 Clinic' }).getByRole('button', { name: /Choose a time/ }).click()
  await expect(dialog.getByText('Free times at Mugda Ward 7 Clinic')).toBeVisible()
  await dialog.locator('.slot-btn').first().click()
  await expect(dialog.getByText('Confirm your booking')).toBeVisible()
  await expect(dialog.getByText(/does not hold any vaccine stock/)).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/book-confirm.png` })
  await dialog.getByRole('button', { name: 'Book this time' }).click()
  await expect(page.getByText(/^Booked\./)).toBeVisible()
  await expect(page.locator('.rec-row', { hasText: 'Mugda Ward 7 Clinic' }).getByRole('button', { name: 'Cancel booking' })).toBeVisible()
  await expect(page.locator('.rec-row', { hasText: 'Booked: Mugda Ward 7 Clinic' })).toBeVisible()   // the recommended row now shows the booking

  const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Download history (PDF)' }).click()])
  expect(download.suggestedFilename()).toBe('vaccination-history-TT-2017-0834.pdf')
})

test('clinic: sees the booking with the name, then cancels it with a reason the family is told', async ({ page, browser }) => {
  await page.setViewportSize({ width: 1280, height: 1000 })
  await signIn(page, 'clinic', '01700000100')
  await page.getByRole('button', { name: 'Appointments', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Appointments and vaccination days' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Vaccination days' })).toBeVisible()
  const row = page.getByRole('row', { name: /Rafi Akter.*Booked/ }).first()
  await expect(row).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/clinic-appointments.png`, fullPage: true })
  await expect(row.getByRole('button', { name: 'Attended' })).toBeDisabled()   // the slot has not started yet

  await row.getByRole('button', { name: 'Cancel', exact: true }).click()
  await page.getByLabel('Reason (the family is told)').fill('Doctor away, please book another day')
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel booking' }).click()
  await expect(page.getByText('Appointment updated')).toBeVisible()
  await expect(page.getByRole('row', { name: /Rafi Akter.*Cancelled.*Doctor away/ }).first()).toBeVisible()

  const ctx = await browser.newContext()
  const fam = await ctx.newPage()
  await signIn(fam, 'family', '01700000001')
  await fam.locator('.top-nav').getByRole('button', { name: /Alerts/ }).click()
  await expect(fam.getByText('Appointment cancelled by the clinic').first()).toBeVisible()
  await ctx.close()
})

test('the clinic can change vaccination days; the page fits a 360px phone', async ({ page }) => {
  await signIn(page, 'clinic', '01700000100')
  await page.getByRole('button', { name: 'Appointments', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Vaccination days' })).toBeVisible()
  await page.getByRole('button', { name: 'Save vaccination days' }).click()
  await expect(page.getByText('Vaccination days saved')).toBeVisible()
  await page.setViewportSize({ width: 360, height: 780 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
})

test('family My vaccinations fits a 360px phone and works in Bangla', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 })
  await signIn(page, 'family', '01700000001')
  await page.getByRole('button', { name: 'বাংলা' }).click()
  await page.locator('.bottom-nav').getByRole('button').first().click()
  await page.getByRole('button', { name: /^আমার টিকা/ }).click()
  await expect(page.getByRole('heading', { name: 'আমার টিকা', level: 1 })).toBeVisible()
  await expect(page.getByText('জাতীয় সূচি অনুযায়ী সুপারিশ')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
  if (shots) await page.screenshot({ path: `${shots}/my-vaccinations-bn-360.png`, fullPage: true })
})
