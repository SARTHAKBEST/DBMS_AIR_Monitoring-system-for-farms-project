import { useEffect, useState } from 'react'
import DataTable from './DataTable.jsx'
import { getAiLog, getAuditStats, getReadings } from '../api.js'

const toTable = (list) => {
  if (!list.length) return { columns: [], rows: [] }
  const columns = Object.keys(list[0])
  return { columns, rows: list.map((r) => columns.map((c) => r[c])) }
}

export default function DataPage() {
  const [readings, setReadings] = useState([])
  const [log, setLog] = useState([])
  const [stats, setStats] = useState(null)
  const [error, setError] = useState('')

  const load = () => Promise.all([getReadings(50), getAiLog(), getAuditStats()])
    .then(([r, l, st]) => { setReadings(r); setLog(l); setStats(st); setError('') })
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
          <li><b>AI_Query_Audit_Log</b> (<u>query_id</u>, request_id, asked_at, question, attempt, generated_sql, outcome, guard_layer, detail): every SQL the AI tried: ok, healed, error or blocked.</li>
          <li><b>dashboard_widgets</b> (<u>widget_id</u>, title, sql_text, chart, created_at): the charts on <i>My dashboard</i>.</li>
        </ul>
        <div className="chips">
          <button onClick={load}>Refresh tables</button>
          <a className="chip linkbtn" href="/api/export.csv?demo=0" download>⬇ Download REAL dataset (CSV, all ESP32 readings)</a>
          <a className="chip linkbtn" href="/api/export.csv?demo=1" download>⬇ Download everything incl. demo (CSV)</a>
        </div>
        <p className="muted small">The database file itself is <code>backend/farm_air.db</code>; you can also open it with “DB Browser for SQLite”.</p>
      </section>
      <section className="card">
        <h2>🛡 AI guardrails (database security)</h2>
        <div className="grid4">
          {[['ok', 'Ran OK'], ['healed', 'Self-healed'], ['error', 'Failed attempts'], ['blocked', 'Blocked']].map(([k, label]) => (
            <div className="card stat" key={k}><span className="stat-label">{label}</span><strong className="stat-value">{stats?.counts?.[k] ?? 0}</strong></div>
          ))}
        </div>
        <ol className="schema guard-list">
          <li><b>Prompt-injection check</b> on the question ("ignore previous instructions", "; DROP …", comments) → refused before any SQL is made.</li>
          <li><b>Write-intent check</b> ("delete / drop / update the readings…") → refused before any SQL is made.</li>
          <li><b>SELECT-only check</b>: the AI's SQL must start with SELECT; one statement only; no comments.</li>
          <li><b>Keyword check</b>: DROP, DELETE, UPDATE, ALTER, INSERT, CREATE, ATTACH, PRAGMA … are rejected.</li>
          <li><b>READ-ONLY role <code>ai_reader</code></b>: the database is opened read-only + <code>PRAGMA query_only</code>; an authorizer allows reading only <i>readings, devices, area_air_quality</i> (not the audit log).</li>
          <li><b>Limits</b>: 2-second time limit, 200 rows. Every attempt is written to <b>AI_Query_Audit_Log</b> with the layer that stopped it.</li>
        </ol>
        {stats?.recent_blocked?.length > 0 && (<>
          <h3>Recently blocked</h3>
          <DataTable columns={['date', 'time', 'question', 'guard_layer', 'detail']}
                     rows={stats.recent_blocked.map((b) => [b.date, b.time, b.question, b.guard_layer, b.detail])} />
        </>)}
      </section>
      <section className="card">
        <h2>readings · newest 50 rows</h2>
        <DataTable columns={r.columns} rows={r.rows} />
      </section>
      <section className="card">
        <h2>AI_Query_Audit_Log · newest 50 rows</h2>
        <DataTable columns={l.columns} rows={l.rows} />
      </section>
    </>
  )
}
