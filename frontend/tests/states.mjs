import assert from 'node:assert/strict'

export async function checkInteractions(page, example) {
  const button = name => page.getByRole('button', { name, exact: true })
  const input = page.getByLabel('Ask a question')
  const run = button('Run query')
  let submissions = 0
  page.on('request', request => {
    if (request.url().endsWith('/ask')) submissions++
  })

  await button('View schema').click()
  await page.locator('summary').first().waitFor()
  const schema = await (await page.request.get('/schema')).json()
  assert.equal(Object.keys(schema.tables).length, 5)
  for (const [name, columns] of Object.entries(schema.tables)) {
    const panel = page.locator('details').filter({ hasText: name })
    await panel.locator('summary').click()
    assert.deepEqual(await panel.locator('dt').allTextContents(), Object.keys(columns))
    assert.deepEqual(await panel.locator('dd').allTextContents(), Object.values(columns))
  }
  await page.keyboard.press('Escape')
  await button('View all').click()
  await page.getByRole('searchbox').fill('no match at all')
  await page.getByText('No matching examples.').waitFor()
  await button('Close').click()
  console.log('PASS five schema panels, example search with no matches, Escape and Close')

  for (const text of ['   ', 'x'.repeat(501)]) {
    await input.fill(text)
    await input.press('Enter')
    assert.ok(await run.isDisabled())
  }
  assert.equal(submissions, 0)
  await input.fill('x'.repeat(500))
  assert.ok(await run.isEnabled())
  await input.fill('Which question is outside the demo?')
  const [unknown] = await Promise.all([page.waitForResponse('**/ask'), run.click()])
  assert.equal(unknown.status(), 422)
  assert.equal((await unknown.json()).detail.code, 'demo_question_unknown')
  await page.getByText('Question outside the demo').waitFor()
  assert.equal(await page.getByText('Query blocked by guardrail').count(), 0)
  console.log('PASS blank, 500 and 501 characters, real HTTP 422 demo_question_unknown')

  const release = Promise.withResolvers()
  await page.route('**/ask', async route => {
    await release.promise
    await route.continue()
  }, { times: 1 })
  await input.fill(example.question)
  await input.press('Enter')
  await page.getByText('Running your query…').waitFor()
  assert.ok(await button('Test guardrail').isDisabled())
  assert.ok(await button('Examples 20').isDisabled())
  assert.ok(!await input.isEditable())
  await input.press('Enter')
  release.resolve()
  await page.locator('code').waitFor()
  assert.equal(submissions, 2)
  await page.context().setOffline(true)
  await run.click()
  await page.getByText(/Could not reach AskLedger/).waitFor()
  assert.equal(await page.locator('pre,table').count(), 0)
  await page.context().setOffline(false)
  await button('Try again').click()
  await page.locator('code').waitFor()
  assert.equal(await page.locator('tbody tr').count(), example.expected.rows.length)
  console.log('PASS delayed request, double Enter, offline failure, stale result removal and retry')

  await page.evaluate(() => {
    navigator.clipboard.writeText = async text => { window.copiedText = text }
  })
  await button('Copy SQL').click()
  await button('Copied').waitFor()
  assert.equal(await page.evaluate(() => window.copiedText), await page.locator('code').textContent())
  console.log('PASS Copy SQL sends exact text to an isolated clipboard stub')
}

export async function checkSimulatedResponses(page, example) {
  const input = page.getByLabel('Ask a question')
  const alert = page.getByRole('alert')
  const run = page.getByRole('button', { name: 'Run query' })
  const nextAsk = options => page.route('**/ask', route => route.fulfill(options), { times: 1 })

  await page.route('**/examples', route => route.abort(), { times: 1 })
  await page.reload()
  await page.getByText('Examples unavailable').waitFor()
  await page.getByRole('button', { name: 'Retry' }).click()
  await page.getByText('Demo mode', { exact: true }).waitFor()
  await input.fill(example.question)
  await nextAsk({ status: 503, json: { detail: 'Synthetic database unavailable' } })
  await run.click()
  await alert.getByText('Synthetic database unavailable').waitFor()
  await nextAsk({ json: {
    sql: 'SELECT po_id FROM purchase_orders LIMIT 1', columns: ['po_id'], rows: [[1, 2]],
    explanation: 'One order.', as_of: '2026-12-28', mode: 'demo', attempts: 1,
  } })
  await run.click()
  await alert.getByText(/Unexpected response/).waitFor()
  await nextAsk({ contentType: 'text/html', body: '<html>Unexpected content</html>' })
  await run.click()
  await alert.getByText(/Unexpected response/).waitFor()
  assert.equal(await page.locator('pre,table').count(), 0)
  await page.getByRole('button', { name: 'Try again' }).click()
  await page.locator('code').waitFor()
  assert.equal(await page.locator('tbody tr').count(), example.expected.rows.length)
  console.log('PASS simulated unavailable examples, database error, invalid JSON and malformed answer')

  await page.route('**/examples', route => route.fulfill({ json: {
    mode: 'model', questions: [example.question], guardrail_example: null,
  } }), { times: 1 })
  await page.reload()
  await page.getByText('Model mode', { exact: true }).waitFor()
  assert.equal(await page.getByRole('button', { name: 'Test guardrail' }).count(), 0)
  await input.fill('List orders matching an empty set.')
  await nextAsk({ json: {
    sql: 'SELECT po_id FROM purchase_orders WHERE 0 LIMIT 100', columns: ['po_id'], rows: [],
    explanation: 'No orders match this condition.', as_of: '2026-12-28', mode: 'model', attempts: 1,
  } })
  await run.click()
  await page.getByText('No matching rows.').waitFor()
  assert.equal(await page.locator('tbody tr').count(), 0)
  await nextAsk({ status: 504, json: { detail: { code: 'model_timeout', message: 'The model timed out.' } } })
  await run.click()
  await alert.getByText('The model timed out.').waitFor()
  assert.equal(await page.locator('pre,table').count(), 0)
  console.log('PASS simulated model UI, empty result and timeout. No live model call or model score.')
}
