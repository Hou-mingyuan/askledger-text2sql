export class ApiError extends Error {
  constructor(code, message) {
    super(message)
    this.code = code
  }
}

async function request(path, question) {
  const options = question === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  }
  // The backend can spend up to 30 seconds on each of two model calls.
  const signal = AbortSignal.timeout(question === undefined ? 10000 : 75000)
  let response, body
  try {
    response = await fetch(path, { ...options, signal, cache: 'no-store' })
    body = await response.json()
  } catch (error) {
    if (signal.aborted) throw new ApiError('timeout', 'The request timed out. Please try again.')
    if (error instanceof SyntaxError) throw invalidResponse()
    throw new ApiError('connection', 'Could not reach AskLedger. Check your connection and try again.')
  }
  if (!response.ok) {
    const detail = body?.detail
    if (typeof detail === 'string') throw new ApiError('service', detail)
    if (typeof detail?.code === 'string' && typeof detail.message === 'string') {
      throw new ApiError(detail.code, detail.message)
    }
    throw invalidResponse()
  }
  return body
}

function invalidResponse() {
  return new ApiError('response', 'Unexpected response from AskLedger. Please try again.')
}

const text = value => typeof value === 'string'
const mode = value => value === 'demo' || value === 'model'

export async function getExamples() {
  const data = await request('/examples')
  if (!mode(data?.mode) || !Array.isArray(data.questions) || !data.questions.every(text)
    || !(data.guardrail_example === null || text(data.guardrail_example))) {
    throw invalidResponse()
  }
  return data
}

export async function getSchema() {
  const data = await request('/schema')
  if (!text(data?.as_of) || !data.tables || typeof data.tables !== 'object'
    || !Object.values(data.tables).every(table => table && typeof table === 'object'
      && Object.values(table).every(text))) throw invalidResponse()
  return data
}

export async function ask(question) {
  const data = await request('/ask', question)
  if (!mode(data?.mode) || !text(data.sql) || !text(data.explanation) || !text(data.as_of)
    || !Array.isArray(data.columns) || !data.columns.every(text) || !data.columns.length
    || !Array.isArray(data.rows) || !data.rows.every(row => Array.isArray(row)
      && row.length === data.columns.length
      && row.every(cell => cell === null || text(cell) || typeof cell === 'number'))) {
    throw invalidResponse()
  }
  return data
}
