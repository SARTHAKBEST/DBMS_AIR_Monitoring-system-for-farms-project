import { useEffect, useState } from 'react'
import DataTable from './DataTable.jsx'
import { getAiLog, getReadings } from '../api.js'

const toTable = (list) => {
  if (!list.length) return { columns: [], rows: [] }
  const columns = Object.keys(list[0])
  return { columns, rows: list.map((r) => columns.map((c) => r[c])) }
}

export default function DataPage() {
  const [readings, setReadings] = useState([])
  const [log, setLog] = useState([])
  const [error, setError] = useState('')

  const load = () => Promise.all([getReadings(50), getAiLog()])
    .then(([r, l]) => { setReadings(r); setLog(l); setError('') })
    .catch((e) => setError(e.message))
  useEffect(() => { load() }, [])

  const r = toTable(readings), l = toTable(log)
  return (
    <>
      {error && <p className="card warn">{error}</p>}
      <section className="card">
        <h2>Database tables (DBMS view)</h2>
        <ul className="schema">
          <li><b>devices</b> (<u>device_id</u>, location, area_type, first_seen, last_seen, co_clean_raw, gas_clean_raw, calibrated_at, last_ip): one row per ESP32.</li>
          <li><b>readings</b> (<u>reading_id</u>, device_id → devices, recorded_at, temperature_c, humidity_pct, co_raw, gas_raw, co_level_pct, gas_level_pct, air_score, status): one row every 3 seconds.</li>
          <li><b>area_air_quality</b> (VIEW): one row per area with readings, avg/worst AQI estimate, avg temperature and humidity.</li>
          <li><b>ai_query_log</b> (<u>query_id</u>, asked_at, question, attempt, generated_sql, outcome, detail): every SQL the AI tried, including blocked ones.</li>
        </ul>
        <div className="chips">
          <button onClick={load}>Refresh tables</button>
          <a className="chip linkbtn" href="/api/export.csv?demo=0" download>⬇ Download REAL dataset (CSV, all ESP32 readings)</a>
          <a className="chip linkbtn" href="/api/export.csv?demo=1" download>⬇ Download everything incl. demo (CSV)</a>
        </div>
        <p className="muted small">The database file itself is <code>backend/farm_air.db</code>; you can also open it with “DB Browser for SQLite”.</p>
      </section>
      <section className="card">
        <h2>readings · newest 50 rows</h2>
        <DataTable columns={r.columns} rows={r.rows} />
      </section>
      <section className="card">
        <h2>ai_query_log · newest 50 rows</h2>
        <DataTable columns={l.columns} rows={l.rows} />
      </section>
    </>
  )
}
