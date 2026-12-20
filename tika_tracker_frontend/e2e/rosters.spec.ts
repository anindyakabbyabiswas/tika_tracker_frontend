import { expect, test } from '@playwright/test'
import { signIn, tag } from './helpers'

// UC-7 (SRS 3.14): an employer adds an employee, the employee accepts on their own account, the employer then sees
// a status; removing them ends the sharing.
test('employer adds an employee who accepts, then removes them', async ({ browser }) => {
  const name = `Karim Test ${tag()}`
  const hr = await (await browser.newContext()).newPage()
  await signIn(hr, 'employer', '01700000500')
  await hr.getByRole('button', { name: 'Add employee' }).click()
  const dialog = hr.getByRole('dialog')
  await dialog.getByLabel('Full name').fill(name)
  await dialog.getByLabel('Mobile number').fill('01700000002')   // Karim's family account
  await dialog.getByLabel('Department').fill('Logistics')
  await dialog.getByRole('button', { name: 'Add employee' }).click()
  const row = hr.getByRole('row', { name: new RegExp(name) })
  await expect(row).toContainText('Waiting for answer')

  const karim = await (await browser.newContext()).newPage()
  await signIn(karim, 'home', '01700000002')
  const card = karim.locator('.share-requests-card')
  await expect(card).toContainText('Shapla Knitwear')
  await card.locator('li', { hasText: name }).getByRole('button', { name: 'Share' }).click()
  await expect(karim.getByText(/Shared with Shapla Knitwear/)).toBeVisible()

  // Once shared, the row shows the name on the person's own record; the department the employer typed stays.
  await hr.reload()
  const shared = hr.getByRole('row', { name: /Logistics/ })
  await expect(shared).toContainText('Karim Akter')
  await expect(shared).toContainText('Sharing')
  await expect(shared.locator('.status-tag')).toHaveCount(2)   // sharing + vaccine status
  await shared.getByRole('button', { name: /^Remove/ }).click()
  await shared.getByRole('button', { name: 'Press again to remove' }).click()
  await expect(shared).toHaveCount(0)
})

// FR-ORG-07: walk-in registration with the duplicate check.
test('clinic registers a walk-in, and a second entry is caught as a possible duplicate', async ({ page }) => {
  const t = tag()
  // A birth date of its own per run, so an earlier run's patient is never a near match.
  const n = Math.floor(Date.now() / 1000), dob = `${1950 + (n % 45)}-${String(1 + Math.floor(n / 45) % 12).padStart(2, '0')}-${String(1 + Math.floor(n / 540) % 28).padStart(2, '0')}`
  await signIn(page, 'clinic-patients', '01700000110')   // Mugda General
  const fill = async () => {
    await page.getByRole('button', { name: 'Register patient' }).click()
    const d = page.getByRole('dialog')
    await d.getByLabel('Name in English').fill(`Sabina Test ${t}`)
    await d.getByLabel('Name in Bangla').fill(`সাবিনা ${t}`)
    await d.getByLabel('Date of birth').fill(dob)
    await d.getByLabel(/^Mobile/).fill('01799000123')
    await d.getByRole('checkbox').check()
    await d.getByRole('button', { name: 'Register patient' }).click()
    return d
  }
  await fill()
  await expect(page.getByText(/Registered\. Tika ID/)).toBeVisible()
  // A new walk-in goes straight to "give a vaccine"; close it here (covered in clinic-stock.spec.ts).
  await expect(page.getByRole('heading', { name: 'Dose given today?' })).toBeVisible()
  await page.getByRole('button', { name: 'Cancel' }).click()
  await expect(page.getByRole('row', { name: new RegExp(`Sabina Test ${t}`) })).toBeVisible()
  const d = await fill()
  await expect(d.getByRole('heading', { name: 'Is this the same person?' })).toBeVisible()
  await d.getByRole('button', { name: 'Cancel' }).click()
  const row = page.getByRole('row', { name: new RegExp(`Sabina Test ${t}`) })
  await row.getByRole('button', { name: /^Remove/ }).click()
  await row.getByRole('button', { name: 'Press again to remove' }).click()
  await expect(row).toHaveCount(0)
})

// FR-ORG-05/06: an agency creates a travel group and adds a client to it.
test('agency creates a group and adds and removes a client', async ({ page }) => {
  const t = tag()
  await signIn(page, 'agency-clients', '01700000200')
  await page.getByRole('button', { name: 'New group' }).click()
  let d = page.getByRole('dialog')
  await d.getByLabel('Group name').fill(`Umrah Test ${t}`)
  await d.getByLabel('Departure date').fill('2027-09-01')
  await d.getByLabel('Planned travellers').fill('20')
  await d.getByRole('button', { name: 'New group' }).click()
  await expect(page.getByRole('tab', { name: new RegExp(`Umrah Test ${t}`) })).toHaveAttribute('aria-selected', 'true')
  await page.getByRole('button', { name: 'Add client' }).click()
  d = page.getByRole('dialog')
  await d.getByLabel('Full name').fill(`Pilgrim ${t}`)
  await d.getByLabel('Mobile number').fill('01799000456')
  await d.getByLabel('Booking reference').fill(`BS-${t}`)
  await d.getByRole('button', { name: 'Add client' }).click()
  const row = page.getByRole('row', { name: new RegExp(`Pilgrim ${t}`) })
  await expect(row).toContainText('Waiting for answer')
  await row.getByRole('button', { name: /^Remove/ }).click()
  await row.getByRole('button', { name: 'Press again to remove' }).click()
  await expect(row).toHaveCount(0)
})
