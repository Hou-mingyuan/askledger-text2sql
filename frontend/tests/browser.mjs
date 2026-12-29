import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { preview } from 'vite'
import { checkInteractions, checkSimulatedResponses } from './states.mjs'

const { questions, as_of } = JSON.parse(await readFile('../eval/questions.json', 'utf8'))
const desktop = { width: 1440, height: 1000 }
const phone = { width: 390, height: 844 }
const packaged = process.argv.includes('--packaged')
const server = packaged ? null : await preview({ preview: { host: '127.0.0.1', port: 0, strictPort: true } })
const baseURL = 'http://127.0.0.1:' + (packaged ? 8000 : server.httpServer.address().port)
const browser = await chromium.launch({ channel: 'chrome' })
const issues = []

async function open(viewport, mobile = false) {
  const page = await browser.newPage({ baseURL, viewport, isMobile: mobile, hasTouch: mobile })
  page.setDefaultTimeout(6500)
  page.on('pageerror', err => issues.push(err.message))
  page.on('request', req => {
    if (new URL(req.url()).origin !== baseURL) issues.push('Unexpected external request')
  })
  await page.goto('/')
  await page.getByText('Demo mode', { exact: true }).waitFor()
  return page
}

async function capture(page, name) {
  if (!process.argv.includes('--capture')) return
  await page.mouse.move(0, 0)
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({
    path: '../docs/evidence/step-3-' + name + '.png', fullPage: true, animations: 'disabled',
  })
}

async function submit(page, action, question, status = 200) {
  const [res] = await Promise.all([page.waitForResponse('**/ask'), action()])
  assert.equal(res.request().method(), 'POST')
  assert.deepEqual(res.request().postDataJSON(), { question })
  assert.equal(res.status(), status)
  return res.json()
}

async function checkAnswer(page, example, action) {
  const question = page.getByLabel('Ask a question')
  assert.equal(await question.inputValue(), example.question)
  const answer = await submit(page, action, example.question)
  assert.equal(answer.mode, 'demo')
  assert.equal(answer.as_of, as_of)
  assert.deepEqual(answer.columns, example.expected.columns)
  assert.deepEqual(answer.rows, example.expected.rows)
  const code = page.locator('pre code')
  await code.waitFor()
  assert.equal(await code.textContent(), answer.sql)
  assert.equal(await page.locator('.explanation p').textContent(), answer.explanation)
  assert.deepEqual((await page.locator('th').allTextContents()).slice(1), answer.columns)
  const rows = await page.locator('tbody tr').evaluateAll(trs => trs.map(tr =>
    Array.from(tr.cells).slice(1).map(cell => cell.textContent)))
  assert.deepEqual(rows, answer.rows.map(row => row.map(value => String(value ?? 'NULL'))))
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth))
  return answer
}

async function checkDemo(page, examples) {
  const button = name => page.getByRole('button', { name, exact: true })
  const run = () => button('Run query').click()
  let rows = 0
  for (const [i, example] of questions.entries()) {
    if (i > 0) await button('Examples 20').click()
    await button(example.question).click()
    const answer = await checkAnswer(page, example, run)
    rows += answer.rows.length
    console.log('PASS', example.id, 'HTTP 200, exact SQL, columns, explanation and rows', answer.rows.length)
    if (i === 0) await capture(page, 'desktop')
  }
  console.log('PASS', questions.length, 'demo questions and', rows, 'rows matched in Chrome')

  const response = await submit(page, () => button('Test guardrail').click(), examples.guardrail_example, 422)
  assert.equal(response.detail.code, 'query_rejected')
  const alert = page.getByRole('alert')
  await alert.getByText('Query blocked by guardrail').waitFor()
  assert.equal(await alert.locator('p').textContent(), response.detail.message)
  assert.equal(await page.locator('pre,table').count(), 0)
  console.log('PASS real POST /ask HTTP 422', JSON.stringify(response))
  await capture(page, 'guardrail')

  await button('Browse examples').click()
  await page.getByRole('searchbox').fill('on hand')
  await button(questions[15].question).click()
  await checkAnswer(page, questions[15], () => page.keyboard.press('Enter'))
  console.log('PASS guardrail recovery via example search and Enter')
}

async function narrowScreen(page) {
  await page.setViewportSize({ width: 320, height: 700 })
  for (const example of [questions[0], questions[14]]) {
    await page.getByRole('button', { name: 'Examples 20' }).tap()
    await page.getByRole('button', { name: example.question }).tap()
    await checkAnswer(page, example, () => page.getByRole('button', { name: 'Run query' }).tap())
    const clipped = await page.evaluate(() => {
      const elements = document.querySelectorAll('textarea, pre, .table-scroll')
      return [...elements].filter(el => el.scrollWidth > el.clientWidth + 1 ||
        (el.matches('textarea') && el.scrollHeight > el.clientHeight + 1)).map(el => el.tagName)
    })
    assert.deepEqual(clipped, [], example.id + ' at 320px')
  }
  console.log('PASS 320px width, supplier counts and long question fit without clipping')
}

try {
  console.log(packaged ? 'Packaged UI' : 'Production preview', 'Chrome', browser.version(), 'and live FastAPI')
  const page = await open(desktop)
  const examples = await (await page.request.get('/examples')).json()
  assert.equal(examples.mode, 'demo')
  assert.deepEqual(examples.questions, questions.map(item => item.question))
  await checkDemo(page, examples)
  const mobile = await open(phone, true)
  await mobile.getByRole('button', { name: questions[1].question }).tap()
  await checkAnswer(mobile, questions[1], () => mobile.getByRole('button', { name: 'Run query' }).tap())
  await capture(mobile, 'mobile')
  console.log('PASS 390x844 touch viewport, unpaid totals and executed SQL')
  await narrowScreen(mobile)
  const interactions = await open(desktop)
  await checkInteractions(interactions, questions[0])
  await checkSimulatedResponses(interactions, questions[0])
  assert.deepEqual(issues, [])
  console.log('PASS no page errors or external requests')
} finally {
  await browser.close()
  await server?.close()
}
