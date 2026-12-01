import { useState } from 'react'
import LineChart from './LineChart.jsx'
import StatusBadge from './StatusBadge.jsx'
import { calibrate } from '../api.js'
import DataTable from './DataTable.jsx'

function Card({ label, value, unit, note }) {
  return (
    <div className="card stat">
      <span className="stat-label">{label}</span>
      <strong className="stat-value">{value ?? '—'}<small>{value !== null && value !== undefined ? unit : ''}</small></strong>
      {note && <span className="muted small">{note}</span>}
    </div>
  )
}

export const AREA_LABELS = {
  farm: '🌾 Farm', greenhouse: '🏡 Greenhouse', cattle_shed: '🐄 Cattle shed',
  vehicle_area: '🚜 Vehicle area', storage: '📦 Storage', other: '📍 Other',
}

// One row per area (= per ESP32 box) with its latest AQI-style estimate
function AreasCard({ areas, selected, onPick }) {
  return (
    <section className="card">
      <h2>All areas · latest reading</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Area</th><th>Type</th><th>AQI estimate</th><th>Status</th><th>Temp °C</th><th>Humidity %</th><th>Device</th><th>ESP32 test page</th></tr>
          </thead>
          <tbody>
            {areas.map((a) => (
              <tr key={a.device_id} className={a.device_id === selected ? 'row-on' : ''} onClick={() => onPick(a.device_id)}>
                <td><span className={a.online ? 'dot-online' : 'dot-offline'} aria-hidden="true" /> {a.area}</td>
                <td>{AREA_LABELS[a.area_type] || a.area_type}</td>
                <td><b>{a.air_score ?? '—'}</b></td>
                <td>{a.status ? <StatusBadge status={a.status} /> : '—'}</td>
                <td>{a.temperature_c ?? '—'}</td>
                <td>{a.humidity_pct ?? '—'}</td>
                <td className="muted">{a.device_id}</td>
                <td>{a.last_ip && !['127.0.0.1', '::1'].includes(a.last_ip)
                  ? <a href={`http://${a.last_ip}/`} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>http://{a.last_ip}/</a>
                  : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">Click a row to see that area below. Green dot = sending data now.</p>
    </section>
  )
}

// Real-time raw data: every reading the ESP32(s) send is stored in the database; the newest 15 appear here
function LiveFeed({ feed, total }) {
  const columns = ['date', 'time', 'area', 'device_id', 'temperature_c', 'humidity_pct', 'co_raw', 'gas_raw', 'aqi_estimate', 'status']
  return (
    <section className="card">
      <div className="chat-top">
        <h2><span className="pulse" aria-hidden="true" /> Live raw data (real time)</h2>
        <span className="muted small">{total} readings stored in the database · refreshes every 2 s</span>
      </div>
      <DataTable columns={columns} rows={feed.map((r) => columns.map((c) => r[c]))} download="farm-air-live.csv" />
      <p className="muted small">co_raw = MQ-7 and gas_raw = MQ-135/MQ-2 analog values (0-4095) exactly as the ESP32 measured them.</p>
    </section>
  )
}

export default function LivePage({ data, onChanged, onPickDevice }) {
  const [calMsg, setCalMsg] = useState('')
  const latest = data.latest
  const device = data.devices.find((d) => d.device_id === data.device_id)

  if (!latest) {
    return (
      <div className="card empty">
        <h2>No readings yet 🌱</h2>
        <p>Open the <b>📶 Connect ESP32</b> tab to connect your sensor box, or try pretend data:</p>
        <pre>cd backend{'\n'}python seed_demo.py      (or)      python fake_esp.py</pre>
      </div>
    )
  }

  const series = (key) => data.history.map((h) => ({ time: h.recorded_at, value: h[key] }))

  async function doCalibrate() {
    if (!window.confirm('Only do this when the sensors are in FRESH, clean air and warmed up for 15+ minutes. Continue?')) return
    try {
      const r = await calibrate(data.device_id)
      setCalMsg(`Saved fresh-air values: MQ-7 = ${r.co_clean_raw}, gas sensor = ${r.gas_clean_raw} (average of ${r.samples} readings).`)
      onChanged()
    } catch (e) { setCalMsg(e.message) }
  }

  return (
    <>
      <LiveFeed feed={data.live_feed} total={data.total_readings} />
      {data.areas.length > 0 && <AreasCard areas={data.areas} selected={data.device_id} onPick={onPickDevice} />}
      <section className="card hero">
        <div>
          <span className="stat-label">Air right now · {device?.location} · {AREA_LABELS[device?.area_type] || ''}</span>
          <div className="hero-row">
            <strong className="hero-number">{latest.air_score ?? '—'}</strong>
            <span className="muted">AQI estimate<br />0 clean · 500 very bad</span>
            <StatusBadge status={latest.status} />
          </div>
          <span className="muted small">Last reading {latest.recorded_at} · estimate from low-cost gas sensors, not an official AQI</span>
        </div>
      </section>

      <section className="grid4">
        <Card label="Temperature (DHT11)" value={latest.temperature_c} unit=" °C" note="DHT11 is accurate to about ±2 °C" />
        <Card label="Humidity (DHT11)" value={latest.humidity_pct} unit=" %" note="about ±5 %" />
        <Card label="Carbon monoxide (MQ-7)" value={latest.co_level_pct} unit=" %" note={`raw ${latest.co_raw ?? '—'} / 4095 · % above fresh air`} />
        <Card label="Smoke & gases (MQ-135/MQ-2)" value={latest.gas_level_pct} unit=" %" note={`raw ${latest.gas_raw ?? '—'} / 4095 · % above fresh air`} />
      </section>

      <section className="card">
        <h2>Farm alerts</h2>
        {data.alerts.length === 0
          ? <p className="ok-line"><StatusBadge status="GOOD" /> Everything looks normal.</p>
          : <ul className="alerts">{data.alerts.map((a, i) => <li key={i}><StatusBadge status={a.level} /> {a.text}</li>)}</ul>}
        <p className="muted small">Simple rules written in backend/database.py (farm_alerts). Use the AI tab for detailed advice.</p>
      </section>

      <section className="charts">
        <LineChart title="Temperature" unit="°C" points={series('temperature_c')} />
        <LineChart title="Humidity" unit="%" points={series('humidity_pct')} />
        <LineChart title="MQ-7 carbon monoxide" unit="raw 0-4095" points={series('co_raw')} digits={0} />
        <LineChart title="MQ-135/MQ-2 smoke & gases" unit="raw 0-4095" points={series('gas_raw')} digits={0} />
      </section>

      <section className="card">
        <h2>Last 24 hours</h2>
        <div className="grid4">
          <Card label="Readings saved" value={data.stats_24h.readings} unit="" />
          <Card label="Min / max temperature" value={data.stats_24h.min_temp !== null ? `${data.stats_24h.min_temp} / ${data.stats_24h.max_temp}` : null} unit=" °C" />
          <Card label="Average humidity" value={data.stats_24h.avg_humidity} unit=" %" />
          <Card label="Poor or danger readings" value={data.stats_24h.bad_air_readings} unit="" />
        </div>
      </section>

      <section className="card">
        <h2>Calibrate gas sensors</h2>
        <p>Gas sensors only tell us <i>how much worse than fresh air</i> it is. Put the box in clean outdoor air, wait 15 minutes, then press the button.
          Current fresh-air values: MQ-7 = <b>{device?.co_clean_raw ?? '400 (default)'}</b>, gas sensor = <b>{device?.gas_clean_raw ?? '400 (default)'}</b>
          {device?.calibrated_at && <> · calibrated {device.calibrated_at}</>}</p>
        <button onClick={doCalibrate}>Calibrate “{data.device_id}” now</button>
        {calMsg && <p role="status">{calMsg}</p>}
      </section>
    </>
  )
}
