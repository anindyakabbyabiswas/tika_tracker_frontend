import { expect, test } from '@playwright/test'
import { API, PASSWORD, signIn, tag } from './helpers'

// Registration no longer assumes one clinic: the family picks any of the approved clinics, and each chosen clinic
// (and only those) sees the new person.
const W7_STAFF = '01700000100', GEN_STAFF = '01700000110'

async function patientNames(request: import('@playwright/test').APIRequestContext, phone: string, clinic: string, q: string) {
  const login = await request.post(`${API}/auth/login`, { data: { phone, password: PASSWORD, panel: 'clinic' } })
  const token = (await login.json()).token
  const r = await request.get(`${API}/clinics/${clinic}/patients?q=${encodeURIComponent(q)}`, { headers: { Authorization: `Bearer ${token}` } })
  return ((await r.json()).rows as { name: { en: string } }[]).map(x => x.name.en)
}

test('a child registered with two chosen clinics shows up at both, and only those', async ({ page, request }) => {
  const id = tag(), first = `Clinic${id}`
  await page.setViewportSize({ width: 390, height: 1000 })
  await signIn(page, 'family', '01700000001')
  await page.locator('.bottom-nav').getByRole('button', { name: 'Family' }).click()
  await page.getByRole('button', { name: /Add/ }).first().click()
  await page.getByLabel('Full name (English)').fill(`${first} Test`)
  await page.getByLabel('Full name (Bangla)').fill('ক্লিনিক পরীক্ষা')
  await page.getByLabel('Date of birth').fill(new Date(Date.now() - 400 * 86400000).toISOString().slice(0, 10))
  await page.getByLabel('Birth registration number').fill(`2025${String(Date.now()).slice(-13)}`)
  await expect(page.getByText('Which clinics do you go to?')).toBeVisible()
  await expect(page.getByLabel(/Mugda Ward 7/)).toBeVisible()
  await expect(page.getByLabel(/Mugda General/)).toBeVisible()
  await expect(page.getByLabel(/Let the clinics I chose/)).toHaveCount(0)   // nothing chosen yet, nothing to share
  await page.getByLabel(/Mugda Ward 7/).check()
  await page.getByLabel(/Mugda General/).check()
  await expect(page.getByLabel(/Let the clinics I chose/)).toBeChecked()
  const created = async () => { const r = await page.waitForResponse(x => new URL(x.url()).pathname === '/persons' && x.request().method() === 'POST'); return (await r.json()).status as string }
  let saved = created()
  await page.getByRole('button', { name: 'Continue' }).click()
  if (await saved === 'possible_duplicate') {   // a rerun can leave a similar child behind: the app asks, we answer "no"
    saved = created()
    await page.getByRole('button', { name: 'No, create a new record' }).click()
  }
  expect(await saved).toBe('created')
  expect(await patientNames(request, W7_STAFF, 'mugda-w7', first)).toEqual([`${first} Test`])
  expect(await patientNames(request, GEN_STAFF, 'mugda-gen', first)).toEqual([`${first} Test`])
})

test('Manage access can share a record with another clinic', async ({ page, request }) => {
  // Morsheda registered nowhere: no clinic sees her. Sharing with Mugda General through Manage access changes that.
  await page.setViewportSize({ width: 390, height: 1000 })
  await signIn(page, 'family', '01700000010')
  await page.locator('.bottom-nav').getByRole('button', { name: 'Profile' }).click()
  await page.getByRole('button', { name: /Privacy/ }).first().click()
  await expect(page.getByRole('heading', { name: 'Who can see this record' })).toBeVisible()
  const share = page.getByLabel('Share with another clinic')
  await expect(share.or(page.getByLabel(/Mugda General Hospital/))).toBeVisible()   // wait for the sharing list to load
  if (await share.count() === 0) await page.getByLabel(/Mugda General Hospital/).click()   // left over from an earlier run: withdraw it first
  await expect(share).toBeVisible()
  await page.getByLabel('Share with another clinic').selectOption({ label: 'Mugda General Hospital · Mugda Ward 6' })
  await page.getByRole('button', { name: 'Share', exact: true }).click()
  await expect(page.getByText(/Mugda General Hospital/).first()).toBeVisible()
  expect(await patientNames(request, GEN_STAFF, 'mugda-gen', 'Morsheda')).toContain('Morsheda Begum')
  expect(await patientNames(request, W7_STAFF, 'mugda-w7', 'Morsheda')).not.toContain('Morsheda Begum')
  await page.getByLabel(/Mugda General Hospital/).click()   // put the record back as it was
  await expect(page.getByLabel(/Mugda General Hospital/)).not.toBeChecked()
})
