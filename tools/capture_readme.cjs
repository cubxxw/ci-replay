// Optional maintainer tool. Both screenshots are crops of the actual offline demo.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { chromium } = require('playwright')

const output = process.argv[2]
if (!output) throw Error('Specify a preview directory')
fs.mkdirSync(output, { recursive: true })

async function capture(browser, name, locale) {
  const context = await browser.newContext({
    viewport: { width: 920, height: 1080 }, reducedMotion: 'reduce',
    deviceScaleFactor: 1, offline: true,
  })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => {
    if (!request.url().startsWith('file:')) errors.push(request.url())
  })
  await page.goto(pathToFileURL(path.resolve(__dirname, '../docs', name)).href)
  async function checkGuide(lang) {
    const link = page.locator('header a:visible')
    assert.equal(await link.count(), 1)
    const href = await link.getAttribute('href')
    const target = lang === 'zh'
      ? '/blob/main/README.zh-CN.md#在自己的项目里试试'
      : '#try-it-on-your-project'
    assert.equal(href, 'https://github.com/cubxxw/ci-replay' + target)
  }
  await checkGuide(locale)
  const missing = () => page.locator('#rows details.lost').evaluateAll(
    rows => rows.map(row => row.dataset.run).sort())
  const job = name => page.locator('#jobs label').filter({ hasText: name })
  async function panel(selector, filename) {
    const box = await page.locator(selector).boundingBox()
    const clip = { x: box.x - 10, y: box.y - 10, width: box.width + 20, height: box.height + 20 }
    await page.screenshot({ path: path.join(output, filename + '-' + locale + '.png'), clip })
  }
  assert.deepEqual(await missing(), ['1'])
  await panel('.box.lead', 'replay')
  await page.locator('#openEvidence').click()
  assert.equal(await page.locator('#rows details.lost[open]').count(), 1)
  await panel('#chart', 'evidence')
  await page.locator('#reset').click()
  assert.deepEqual(await missing(), [])
  await job('Linux').click()
  assert.deepEqual(await missing(), ['2'])
  await job('Windows').click()
  assert.deepEqual(await missing(), ['1', '2', '3'])
  await page.locator('#lang').click()
  await checkGuide(locale === 'zh' ? 'en' : 'zh')
  assert.deepEqual(await missing(), ['1', '2', '3'])
  await page.locator('#reset').click()
  assert.deepEqual(await missing(), [])
  await page.reload()
  for (const width of [320, 390]) {
    await page.setViewportSize({ width, height: 844 })
    await checkGuide(locale)
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width)
    await job('Windows').click()
    assert.deepEqual(await missing(), [])
    await job('Windows').click()
    assert.deepEqual(await missing(), ['1'])
  }
  assert.deepEqual(errors, [])
  await context.close()
  console.log(name, 'OK')
}

;(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH })
  try {
    await capture(browser, 'zh.html', 'zh')
    await capture(browser, 'index.html', 'en')
  } finally {
    await browser.close()
  }
})().catch(error => { console.error(error); process.exitCode = 1 })
