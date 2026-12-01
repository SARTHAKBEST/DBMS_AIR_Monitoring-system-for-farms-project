import { useEffect, useState } from 'react'
import AutoChart, { analyse } from './AutoChart.jsx'
import DataTable from './DataTable.jsx'
import { deleteWidget, getWidgets } from '../api.js'

// "My dashboard": every card is a saved SQL query (table dashboard_widgets).
// The backend re-runs each one (read-only, through the same guardrails) and the result becomes a chart automatically.
function Widget({ w, onRemove }) {
  const [showTable, setShowTable] = useState(false)
  const kind = w.result ? analyse(w.result, w.chart).kind : 'error'
  return (
    <article className="card widget">
      <div className="widget-head">
        <h3>{w.title}</h3>
        <button type="button" className="chip small-btn" title="Remove from dashboard" onClick={() => onRemove(w.widget_id)}>✕</button>
      </div>
      {w.error && <p className="warn">{w.error}</p>}
      {w.result && w.result.rows.length === 0 && <p className="muted">No data yet for this chart.</p>}
      {w.result && w.result.rows.length > 0 && (
        <>
          <AutoChart result={w.result} preferred={w.chart} />
          {(kind === 'table' || showTable) && <DataTable columns={w.result.columns} rows={w.result.rows.slice(0, 50)} />}
          <div className="widget-foot">
            {kind !== 'table' && <button type="button" className="chip small-btn" onClick={() => setShowTable(!showTable)}>{showTable ? 'Hide table' : 'Show table'}</button>}
            <details><summary className="small">SQL</summary><pre>{w.sql_text}</pre></details>
          </div>
        </>
      )}
    </article>
  )
}

export default function DashboardPage() {
  const [widgets, setWidgets] = useState(null)
  const [error, setError] = useState('')

  const load = () => getWidgets().then((w) => { setWidgets(w); setError('') }).catch((e) => setError(e.message))
  useEffect(() => {
    load()
    const t = setInterval(load, 10000)
    return () => clearInterval(t)
  }, [])

  async function remove(id) {
    if (!window.confirm('Remove this chart from the dashboard?')) return
    await deleteWidget(id).catch((e) => setError(e.message))
    load()
  }

  return (
    <>
      <section className="card">
        <h2>📊 My dashboard: structured data → charts</h2>
        <p className="muted">Every card is a saved SQL query from the <code>dashboard_widgets</code> table. It is re-run (read-only, through the same guardrails)
          every 10 seconds and its table is turned into the right picture automatically: over time → line chart, per area/status → bar chart,
          one row → number cards. Add more with <b>📌 Add to My dashboard</b> under any chatbot answer.</p>
      </section>
      {error && <p className="card warn">{error}</p>}
      {!widgets && !error && <p className="muted">Loading…</p>}
      {widgets && widgets.length === 0 && <p className="card muted">No charts yet. Ask the chatbot something and press 📌 Add to My dashboard.</p>}
      <div className="widgets">
        {widgets && widgets.map((w) => <Widget key={w.widget_id} w={w} onRemove={remove} />)}
      </div>
    </>
  )
}
