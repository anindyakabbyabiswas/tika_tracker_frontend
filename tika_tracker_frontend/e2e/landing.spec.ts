import { expect, test } from '@playwright/test'
import { setTheme, signIn } from './helpers'

// SRS 6.1: the landing page reads as a product page in both themes and at phone, tablet and desktop widths.
for (const theme of ['light', 'dark'] as const) for (const width of [360, 768, 1280]) {
  test(`landing page at ${width}px, ${theme}`, async ({ page }, info) => {
    await setTheme(page, theme)
    await page.setViewportSize({ width, height: 900 })
    await page.goto('/#landing')
    await expect(page.getByRole('heading', { level: 1 })).toContainText('Every dose for everyone in your family')
    const text = await page.locator('main').innerText()
    expect(text).not.toMatch(/\b(this|that) panel\b/i)
    expect(text).not.toMatch(/prototype|sample data/i)
    // Nothing spills sideways.
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    for (const id of ['hero-title', 'how-title', 'feat-title', 'who-title', 'priv-title']) await expect(page.locator(`#${id}`)).toBeVisible()
    await page.screenshot({ path: info.outputPath(`landing-${width}-${theme}.png`), fullPage: true })
  })
}

test('landing page in Bangla', async ({ page }) => {
  await page.goto('/#landing')
  await page.getByRole('button', { name: 'বাংলা' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('পরিবারের সবার প্রতিটি ডোজ')
})

// Overlays: one solid scrim in both themes, toasts above it, and dialogs on an opaque surface.
for (const theme of ['light', 'dark'] as const) test(`dialog scrim and surface are opaque, ${theme}`, async ({ page }) => {
  await setTheme(page, theme)
  await signIn(page, 'employer', '01700000500')
  await page.getByRole('button', { name: 'Add employee' }).click()
  const scrim = await page.locator('.tika-scrim').evaluate(e => getComputedStyle(e).backgroundColor)
  expect(scrim).toBe(theme === 'dark' ? 'rgba(0, 0, 0, 0.7)' : 'rgba(4, 17, 32, 0.62)')
  const surface = await page.getByRole('dialog').evaluate(e => getComputedStyle(e).backgroundColor)
  expect(surface).toMatch(/^rgb\(/)   // rgb(), never a see-through rgba()
  const toastZ = await page.evaluate(() => { const t = document.createElement('div'); t.className = 'toast'; document.body.append(t); const z = getComputedStyle(t).zIndex; t.remove(); return Number(z) })
  expect(toastZ).toBeGreaterThan(50)
})
