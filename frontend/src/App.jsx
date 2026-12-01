import { useCallback, useEffect, useState } from 'react'
import { getDashboard } from './api.js'
import LivePage, { AREA_LABELS } from './components/LivePage.jsx'
import ChatPage from './components/ChatPage.jsx'
import DataPage from './components/DataPage.jsx'
import ConnectPage from './components/ConnectPage.jsx'
import DashboardPage from './components/DashboardPage.jsx'

const TABS = [
  { id: 'live', label: 'Live monitor' },
  { id: 'ask', label: '🤖 AI chatbot' },
  { id: 'dash', label: '📊 My dashboard' },
  { id: 'data', label: 'Database' },
  { id: 'connect', label: '📶 Connect ESP32' },
]

export default function App() {
  const [tab, setTab] = useState('live')
  const [deviceId, setDeviceId] = useState('')
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  const refresh = useCallback(() => {
    getDashboard(deviceId)
      .then((d) => { setData(d); setError('') })
      .catch((e) => setError(e.message))
  }, [deviceId])

  // Ask the backend for fresh numbers every 2 seconds (the ESP32 sends raw readings every 3 seconds)
  useEffect(() => {
    refresh()
    const timer = setInterval(refresh, 2000)
    return () => clearInterval(timer)
  }, [refresh])

  const device = data?.devices.find((d) => d.device_id === data.device_id)

  return (
    <div className="app">
      <header>
        <div className="brand"><span className="logo" aria-hidden="true">🌾</span> Farm Air Monitor</div>
        <nav>
          {TABS.map((t) => (
            <button key={t.id} className={tab === t.id ? 'tab on' : 'tab'} onClick={() => setTab(t.id)}>{t.label}</button>
          ))}
        </nav>
        {data && data.devices.length > 0 && (
          <div className="device-pick">
            <span className={device?.online ? 'dot-online' : 'dot-offline'} aria-hidden="true" />
            <select value={data.device_id || ''} onChange={(e) => setDeviceId(e.target.value)} aria-label="Device">
              {data.devices.map((d) => <option key={d.device_id} value={d.device_id}>{d.location} · {AREA_LABELS[d.area_type] || d.area_type}</option>)}
            </select>
            <span className="small">{device?.online ? 'online' : 'offline'}</span>
          </div>
        )}
      </header>

      <main>
        {error && <p className="card warn" role="alert">{error}</p>}
        {!data && !error && <p className="muted">Loading…</p>}
        {data && tab === 'live' && <LivePage data={data} onChanged={refresh} onPickDevice={setDeviceId} />}
        {data && tab === 'ask' && <ChatPage aiEnabled={data.ai_enabled} model={data.model} />}
        {data && tab === 'data' && <DataPage />}
        {tab === 'dash' && <DashboardPage />}
        {tab === 'connect' && <ConnectPage />}
      </main>
      <footer className="muted small">ESP32 + DHT11 + MQ-7 + MQ-135/MQ-2 → Python + SQLite → React · AI by OpenAI</footer>
    </div>
  )
}
