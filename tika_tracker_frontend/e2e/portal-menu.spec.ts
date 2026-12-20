import { expect, test } from '@playwright/test'
import { setTheme, signIn } from './helpers'

// The portal switcher is a solid surface the moment it opens: opaque colour, nothing from the page painted over it,
// and nothing visible through it (no opacity, blur or blend on the menu or its wrapper).
for (const theme of ['light', 'dark'] as const) {
  test(`portal switcher menu is solid over the Add a person page (${theme})`, async ({ page }) => {
    await setTheme(page, theme)
    await page.setViewportSize({ width: 760, height: 900 })
    await signIn(page, 'family', '01700000001')
    await page.locator('.top-nav, .bottom-nav').getByRole('button', { name: 'Family' }).first().click()
    await page.getByRole('button', { name: /Add/ }).first().click()
    await page.locator('button[aria-haspopup=menu]').first().click()
    const menu = page.locator('[role=menu]').first()
    await menu.waitFor()
    const info = await menu.evaluate(e => {
      const layers: { opacity: string; bg: string; blur: string; blend: string }[] = []
      for (let n: Element | null = e; n && n !== document.body; n = n.parentElement) {
        const c = getComputedStyle(n)
        layers.push({ opacity: c.opacity, bg: c.backgroundColor, blur: c.backdropFilter, blend: c.mixBlendMode })
      }
      const r = e.getBoundingClientRect(); let covered = 0, total = 0
      for (let x = 1; x <= 9; x++) for (let y = 1; y <= 9; y++) {
        total++; const t = document.elementFromPoint(r.left + (r.width * x) / 10, r.top + (r.height * y) / 10)
        if (t && e.contains(t)) covered++
      }
      return { layers, covered, total }
    })
    for (const l of info.layers) { expect(l.opacity).toBe('1'); expect(l.blur).toBe('none'); expect(l.blend).toBe('normal') }
    expect(info.layers[0].bg).toMatch(/^rgb\(/)            // opaque colour, never rgba(...)
    expect(info.covered).toBe(info.total)                  // the menu, not the page, is on top at every sampled point
    if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/portal-menu-${theme}.png` })
  })
}
