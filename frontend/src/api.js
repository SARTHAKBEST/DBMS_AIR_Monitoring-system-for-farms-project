// All talking to the Python backend happens here.
// The OpenAI key is NOT here - it stays safely in backend/.env.

async function call(path, body) {
  const options = body === undefined
    ? {}
    : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
  let response
  try {
    response = await fetch(path, options)
  } catch {
    throw new Error('Cannot reach the backend. Is "python server.py" running?')
  }
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`)
  return data
}

export const getDashboard = (deviceId) =>
  call('/api/dashboard' + (deviceId ? `?device_id=${encodeURIComponent(deviceId)}` : ''))
export const getReadings = (limit = 50) => call(`/api/readings?limit=${limit}`)
export const getQuickQuestions = () => call('/api/quick')
export const runQuickQuestion = (id) => call('/api/quick', { id })
export const askAI = (question, history = []) => call('/api/ask', { question, history })
export const getAdvice = (language) => call('/api/advice', { language })
export const calibrate = (deviceId) => call('/api/calibrate', { device_id: deviceId })
export const getAiLog = () => call('/api/ai-log')
export const getConnectStatus = () => call('/api/connect-status')
export const healDemo = () => call('/api/heal-demo', {})
export const getAuditStats = () => call('/api/audit-stats')
export const getWidgets = () => call('/api/widgets')
export const addWidget = (title, sql, chart = 'auto') => call('/api/widgets', { title, sql, chart })
export const deleteWidget = (widgetId) => call('/api/widgets/delete', { widget_id: widgetId })
