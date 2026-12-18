import { expect, test } from '@playwright/test'
import { API, PASSWORD, signIn } from './helpers'

const PANELS = ['family', 'clinic', 'employer', 'agency', 'admin'] as const
const HOME = { family: 'home', clinic: 'clinic', employer: 'employer', agency: 'agency', admin: 'admin' } as const

// FR-ACC-06: every seeded demo account signs in to its own portal through the API.
test('every demo account signs in to its own portal only', async ({ request }) => {
  for (const panel of PANELS) {
    const list = await (await request.get(`${API}/auth/demo-accounts?panel=${panel}`)).json()
    expect(list.accounts.length).toBeGreaterThan(0)
    for (const a of list.accounts) {
      const ok = await request.post(`${API}/auth/login`, { data: { phone: a.phone, password: PASSWORD, panel } })
      expect(ok.status(), `${a.display_name} -> ${panel}`).toBe(200)
      const other = panel === 'family' ? 'clinic' : 'family'
      const wrong = await request.post(`${API}/auth/login`, { data: { phone: a.phone, password: PASSWORD, panel: other } })
      expect(wrong.status(), `${a.display_name} must not open ${other}`).toBeGreaterThanOrEqual(400)
    }
  }
})

// One account per portal through the real sign-in page.
for (const [panel, phone, heading] of [
  ['family', '01700000001', /Rina/], ['clinic', '01700000100', /care team/], ['employer', '01700000500', /Shapla Knitwear/],
  ['agency', '01700000200', /Baitul Safar/], ['admin', '01700000300', /admin/i],
] as const) {
  test(`${panel} portal signs in through the page`, async ({ page }) => {
    await signIn(page, HOME[panel], phone)
    await expect(page.getByRole('heading', { level: 1 }).first()).toContainText(heading)
  })
}
