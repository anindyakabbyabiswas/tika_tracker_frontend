import { expect, test } from '@playwright/test'
import { signIn } from './helpers'

// FR-NTF-01..04: live Alerts screen replaces static sample data; EN/BN; mark all read; fits 360px phone.
test('live alerts screen shows empty or real notifications in EN and BN and fits 360px', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 })
  await signIn(page, 'family', '01700000001')
  await page.locator('.bottom-nav').getByRole('button', { name: 'Alerts' }).click()
  await expect(page.getByRole('heading', { name: 'Alerts for your family' })).toBeVisible()
  await expect(page.locator('main')).not.toContainText('TODAY · 5 DECEMBER')
  await expect(page.locator('main')).toContainText('stay free on every plan')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
  await page.getByRole('button', { name: 'বাংলা' }).click()
  await expect(page.getByRole('heading', { name: 'আপনার পরিবারের সতর্কবার্তা' })).toBeVisible()
})
