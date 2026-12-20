import { expect, test } from '@playwright/test'
import { signIn, tag } from './helpers'

// FR-MYV-05: a family member adds a certificate to a child's record, links it to a dose, then removes it.
const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(64)])
const shots = process.env.E2E_SHOTS

test('add, list and remove a certificate on Rafi’s record', async ({ page }) => {
  const name = `rabies-cert-${tag()}.png`
  await page.setViewportSize({ width: 390, height: 900 })
  await signIn(page, 'family', '01700000001')
  await page.locator('.bottom-nav').getByRole('button', { name: 'Family' }).click()
  await page.getByRole('button', { name: /Open record/ }).nth(4).click()
  await expect(page.getByText('Certificates', { exact: true })).toBeVisible()
  await page.getByLabel('Photo or PDF (up to 5 MB)').setInputFiles({ name, mimeType: 'image/png', buffer: PNG })
  await page.getByLabel('Belongs to dose').selectOption({ index: 1 })
  await page.getByRole('button', { name: 'Add certificate' }).click()
  await expect(page.getByText('Certificate added')).toBeVisible()
  const open = page.getByRole('button', { name: new RegExp(`Open: ${name}`) })
  await expect(open).toBeVisible()
  if (shots) await page.screenshot({ path: `${shots}/certificates.png`, fullPage: true })
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
  await page.getByRole('button', { name: new RegExp(`Remove: ${name}`) }).click()
  await expect(page.getByText('Certificate removed')).toBeVisible()
  await expect(open).toHaveCount(0)
})

test('a wrong file type is refused with a clear message', async ({ page }) => {
  await signIn(page, 'family', '01700000001')
  await page.setViewportSize({ width: 390, height: 900 })
  await page.locator('.bottom-nav').getByRole('button', { name: 'Family' }).click()
  await page.getByRole('button', { name: /Open record/ }).nth(4).click()
  await page.getByLabel('Photo or PDF (up to 5 MB)').setInputFiles({ name: 'x.pdf', mimeType: 'application/pdf', buffer: Buffer.from('<html>not a pdf</html>') })
  await page.getByRole('button', { name: 'Add certificate' }).click()
  await expect(page.getByRole('alert')).toContainText('PDF, JPEG or PNG')
})
