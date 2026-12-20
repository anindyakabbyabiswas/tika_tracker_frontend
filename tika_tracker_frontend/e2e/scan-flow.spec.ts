import { expect, test } from '@playwright/test'
import { deflateSync } from 'node:zlib'
import { signIn } from './helpers'

// UC-2: pick a person, upload a card photo, mark the dose table, skip the name, read, review. The local API has no
// AI key, so the seeded sample result comes back; this proves the screen and the /scans round trip.
function crc(buf: Buffer) { let c = ~0; for (const b of buf) { c ^= b; for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xedb88320 : c >>> 1 } return ~c >>> 0 }
function chunk(type: string, data: Buffer) {
  const t = Buffer.concat([Buffer.from(type), data]), len = Buffer.alloc(4), sum = Buffer.alloc(4)
  len.writeUInt32BE(data.length); sum.writeUInt32BE(crc(t)); return Buffer.concat([len, t, sum])
}
function whitePng(w = 400, h = 300) {
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 2
  const raw = Buffer.concat(Array.from({ length: h }, () => Buffer.concat([Buffer.from([0]), Buffer.alloc(w * 3, 255)])))
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))])
}

test('scan an old card: upload, mark the table, read, review', async ({ page }) => {
  const calls: string[] = []
  page.on('response', r => { if (new URL(r.url()).pathname === '/scans') calls.push(`${r.request().method()} ${r.status()}`) })
  await page.setViewportSize({ width: 390, height: 900 })
  await signIn(page, 'family', '01700000001')
  await page.locator('.bottom-nav').getByRole('button', { name: 'Scan' }).click()
  await page.getByRole('button', { name: /Rafi/ }).first().click()
  await page.locator('input[type=file]').setInputFiles({ name: 'card.png', mimeType: 'image/png', buffer: whitePng() })
  const area = page.locator('.crop-area')
  await expect(area).toBeVisible()
  const b = (await area.boundingBox())!
  await page.mouse.move(b.x + b.width * 0.1, b.y + b.height * 0.2)
  await page.mouse.down(); await page.mouse.move(b.x + b.width * 0.9, b.y + b.height * 0.8, { steps: 5 }); await page.mouse.up()
  await page.getByRole('button', { name: 'Next' }).click()
  await page.getByRole('button', { name: 'Skip' }).click()
  await expect(page.getByRole('button', { name: /Save to Rafi/ })).toBeVisible({ timeout: 90000 })
  expect(calls).toEqual(['POST 200'])
})
