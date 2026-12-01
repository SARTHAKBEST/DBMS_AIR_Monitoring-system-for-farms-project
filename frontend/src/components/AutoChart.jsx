import { useState } from 'react'
import LineChart from './LineChart.jsx'

// STRUCTURED DATA -> DASHBOARD
// Looks at any SQL result (columns + rows) and picks the right picture automatically:
//   1 row                         -> number cards (KPI)
//   date + time + numbers         -> line chart over time
//   a name column (area, status…) -> bar chart, one bar per name
//   anything else                 -> table only

const nice = (c) => c.replaceAll('_', ' ').replace(/\baqi\b/i, 'AQI')
const IGNORE = /(^|_)(id|reading_id|query_id|widget_id|attempt|raw_id)$/i

export function analyse(result, preferred = 'auto') {
  if (!result || !result.rows || result.rows.length === 0) return { kind: 'empty' }
  const { columns, rows } = result
  const isNum = (i) => rows.some((r) => typeof r[i] === 'number') && rows.every((r) => r[i] === null || typeof r[i] === 'number')
  const metrics = columns.map((c, i) => i).filter((i) => isNum(i) && !IGNORE.test(columns[i]))
  // the time axis = the first date/time column pair (made by the backend's date+time splitter)
  const firstPair = columns.findIndex((c, i) => /(^|_)date$/.test(c) && /(^|_)time$/.test(columns[i + 1] || '') && !/^as_of/.test(c))
  const dateIdx = firstPair, timeIdx = firstPair >= 0 ? firstPair + 1 : -1
  const category = columns.findIndex((c, i) => !metrics.includes(i) && !/(date|time)$/.test(c) &&
    rows.every((r) => r[i] === null || typeof r[i] === 'string'))
  const uniqueTimes = dateIdx >= 0 ? new Set(rows.map((r) => `${r[dateIdx]} ${r[timeIdx]}`)).size : 0

  let kind = 'table'
  if (metrics.length && rows.length === 1) kind = 'kpi'
  else if (metrics.length && dateIdx >= 0 && uniqueTimes >= 3 && (category < 0 || new Set(rows.map((r) => r[category])).size === 1)) kind = 'line'
  else if (metrics.length && category >= 0 && rows.length <= 25 && new Set(rows.map((r) => r[category])).size === rows.length) kind = 'bar'
  if (preferred !== 'auto' && preferred !== kind) {
    if (preferred === 'table') kind = 'table'
    else if (preferred === 'kpi' && metrics.length) kind = 'kpi'
    else if (preferred === 'line' && metrics.length && dateIdx >= 0) kind = 'line'
    else if (preferred === 'bar' && metrics.length && category >= 0) kind = 'bar'
  }
  return { kind, metrics, dateIdx, timeIdx, category }
}

function Kpis({ result, metrics }) {
  const row = result.rows[0]
  const label = result.columns.findIndex((c) => /^(area|location|device_id|status)$/.test(c))
  return (
    <div className="kpis">
      {label >= 0 && <div className="kpi"><span>{nice(result.columns[label])}</span><strong className="kpi-text">{row[label]}</strong></div>}
      {metrics.map((i) => (
        <div className="kpi" key={i}><span>{nice(result.columns[i])}</span><strong>{row[i] ?? '—'}</strong></div>
      ))}
    </div>
  )
}

function Bars({ result, metric, category }) {
  const rows = result.rows.filter((r) => r[metric] !== null)
  const max = Math.max(1, ...rows.map((r) => r[metric]))
  return (
    <div className="bars" role="img" aria-label={`${nice(result.columns[metric])} by ${nice(result.columns[category])}`}>
      {rows.map((r, i) => (
        <div className="bar-row" key={i} title={`${r[category]}: ${r[metric]}`}>
          <span className="bar-label">{r[category]}</span>
          <div className="bar-track"><i style={{ width: `${(100 * r[metric]) / max}%` }} /></div>
          <b>{r[metric]}</b>
        </div>
      ))}
    </div>
  )
}

export default function AutoChart({ result, preferred = 'auto' }) {
  const info = analyse(result, preferred)
  const [pick, setPick] = useState(null)
  if (info.kind === 'empty' || info.kind === 'table') return null
  if (info.kind === 'kpi') return <Kpis result={result} metrics={info.metrics} />
  const best = [/aqi|air_score/i, /temp/i, /humid/i].map((re) => info.metrics.find((i) => re.test(result.columns[i]))).find((i) => i !== undefined)
  const metric = info.metrics.includes(pick) ? pick : (best ?? info.metrics[0])
  const chooser = info.metrics.length > 1 && (
    <label className="metric-pick">Show:{' '}
      <select value={metric} onChange={(e) => setPick(Number(e.target.value))}>
        {info.metrics.map((i) => <option key={i} value={i}>{nice(result.columns[i])}</option>)}
      </select>
    </label>
  )
  if (info.kind === 'line') {
    const points = result.rows
      .map((r) => ({ time: `${r[info.dateIdx]} ${r[info.timeIdx]}`, value: r[metric] }))
      .sort((a, b) => a.time.localeCompare(b.time))
    return (
      <div className="autochart">
        {chooser}
        <LineChart title={nice(result.columns[metric])} unit={/temp/.test(result.columns[metric]) ? '°C' : /humid/.test(result.columns[metric]) ? '%' : 'value'}
                   points={points} digits={Number.isInteger(points[0]?.value) ? 0 : 1} />
      </div>
    )
  }
  return (
    <div className="autochart">
      {chooser}
      <h4 className="chart-title">{nice(result.columns[metric])} by {nice(result.columns[info.category])}</h4>
      <Bars result={result} metric={metric} category={info.category} />
    </div>
  )
}
