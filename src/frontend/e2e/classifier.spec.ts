import { expect, test, type Page } from '@playwright/test'
import { resolve } from 'node:path'

const portrait = resolve('../../tests/fixtures/deep160-v1/portrait.png')

async function capture(page: Page, name: string) {
  if (process.env.SVVI_SCREENSHOTS) {
    // On a cold cloud load the CSS illustration can still be decoding after the fonts.
    await page.locator('.hero').evaluate(async hero => {
      const background = getComputedStyle(hero, '::before').backgroundImage
      const banner = new Image()
      banner.src = JSON.parse(background.slice(4, -1))
      await Promise.all([document.fonts.ready, banner.decode(), ...Array.from(document.images, img => img.decode())])
    })
    await page.screenshot({ path: resolve(process.env.SVVI_SCREENSHOTS, name + '.png'), fullPage: true })
  }
}

test('keyboard upload displays the API winner and all ten scores after a client route refresh', async ({ page }) => {
  await page.goto('/classify/new')
  await page.reload()
  const choose = page.getByRole('button', { name: 'Choose photo' })
  await expect(choose).toBeVisible()
  await capture(page, 'upload')
  await choose.focus()
  const dialog = page.waitForEvent('filechooser')
  await page.keyboard.press('Enter')
  await (await dialog).setFiles(portrait)
  await expect(page.getByAltText('Preview of portrait.png')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Classify photo' })).toBeFocused()
  const answer = page.waitForResponse('**/api/classify')
  await page.getByRole('button', { name: 'Classify photo' }).press('Enter')
  const response = await answer
  expect(response.status()).toBe(200)
  const prediction = await response.json()
  expect(prediction.label).toBe('butterfly')
  expect(prediction.score).toBeCloseTo(0.997485, 4)
  await expect(page.getByRole('heading', { name: /butterfly/i })).toBeVisible()
  await expect(page.getByText('99.75%', { exact: true }).first()).toBeVisible()
  await page.getByRole('button', { name: 'View all 10 scores' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(10)
  await page.getByRole('button', { name: 'Start over' }).click()
  await expect(choose).toBeFocused()
})

test('the mobile gallery posts a real example and returns to the chooser', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  await capture(page, 'mobile')
  await page.getByRole('button', { name: 'Classify example: elephant' }).click()
  await expect(page.getByRole('heading', { name: /^elephant$/i })).toBeVisible()
  await capture(page, 'mobile-result')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  await page.getByRole('button', { name: 'Remove photo' }).click()
  await expect(page.getByRole('heading', { name: 'Try an example' })).toBeVisible()
})

test('server rejection and a retry recover without leaving an old prediction', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Classify example: dog' }).click()
  await expect(page.getByRole('heading', { name: /^dog$/i })).toBeVisible()
  await capture(page, 'prediction')
  await page.locator('input[type=file]').setInputFiles({ name: 'broken.png', mimeType: 'image/png', buffer: Buffer.from('broken') })
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.getByRole('heading', { name: /^dog$/i })).toHaveCount(0)
  await page.route('**/api/classify', route => route.fulfill({ status: 503 }), { times: 1 })
  await page.getByRole('button', { name: 'Classify example: horse' }).click()
  await expect(page.getByRole('alert')).toContainText('unavailable')
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('heading', { name: /^horse$/i })).toBeVisible()
})

test('client routes serve index.html and missing files return 404', async ({ request }) => {
  const index = await request.get('/index.html')
  expect(index.status()).toBe(200)
  const html = await index.text()
  expect(html).toContain('FaunaLens')
  for (const path of ['/', '/apiary', '/first/nested', '/api/missing']) {
    const response = await request.get(path)
    expect(response.status()).toBe(200)
    expect(response.headers()['content-type']).toContain('text/html')
    expect(await response.text()).toBe(html)
  }
  for (const path of ['/assets/missing.js', '/model/model.onnx']) {
    const response = await request.get(path)
    expect(response.status()).toBe(404)
    expect(response.headers()['content-type'] ?? '').not.toMatch(/text\/html/)
    expect(await response.text()).not.toContain('<!doctype html>')
  }
  expect((await request.get('/examples/dog.jpg')).headers()['content-type']).toBe('image/jpeg')
})

test('all example photos use their real API response and the help dialog works at narrow widths', async ({ page }) => {
  await page.goto('/')
  await page.setViewportSize({ width: 320, height: 720 })
  await page.getByRole('button', { name: 'How it works' }).click()
  await expect(page.getByRole('dialog')).toContainText('74.94%')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await page.getByRole('button', { name: 'Photo credits' }).click()
  await expect(page.getByRole('dialog').getByRole('listitem')).toHaveCount(10)
  await page.getByRole('button', { name: 'Close' }).click()
  const examples = page.getByRole('button', { name: /^Classify example/ })
  await expect(examples).toHaveCount(10)
  for (let i = 0; i < 10; i++) {
    const reply = page.waitForResponse('**/api/classify')
    await examples.nth(i).click()
    const model = await (await reply).json()
    await expect(page.locator('.winner h3')).toHaveText(model.label)
    const score = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 2 }).format(model.score)
    await expect(page.locator('.winner strong')).toHaveText(score)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320)
    await page.getByRole('button', { name: 'Start over' }).click()
  }
})
