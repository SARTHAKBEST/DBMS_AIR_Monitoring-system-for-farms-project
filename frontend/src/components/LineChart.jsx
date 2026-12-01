import { useRef, useState } from 'react'

// A small line chart drawn with SVG (no chart library needed).
// points = [{ time: '2026-12-01 10:05:00', value: 27.4 }, ...]   (value may be null = gap)
export default function LineChart({ title, unit, points, digits = 1 }) {
  const [hover, setHover] = useState(null)
  const svgRef = useRef(null)
  const W = 560, H = 170, L = 44, R = 12, T = 12, B = 26

  const values = points.map((p) => p.value).filter((v) => v !== null && v !== undefined)
  if (values.length < 2) {
    return (
      <figure className="chart">
        <figcaption>{title}</figcaption>
        <p className="muted">Waiting for at least 2 readings…</p>
      </figure>
    )
  }

  let min = Math.min(...values), max = Math.max(...values)
  if (max - min < 1) { min -= 1; max += 1 }
  const pad = (max - min) * 0.1
  min -= pad; max += pad
  const x = (i) => L + (i * (W - L - R)) / (points.length - 1)
  const y = (v) => T + ((max - v) * (H - T - B)) / (max - min)

  // Split into segments so missing readings show as gaps (not fake lines)
  const segments = []
  let current = []
  points.forEach((p, i) => {
    if (p.value === null || p.value === undefined) { if (current.length) segments.push(current); current = [] }
    else current.push(`${x(i).toFixed(1)},${y(p.value).toFixed(1)}`)
  })
  if (current.length) segments.push(current)

  const ticks = [0, 1, 2, 3].map((k) => min + ((max - min) * k) / 3)
  const labelIdx = [0, Math.floor((points.length - 1) / 2), points.length - 1]
  const hh = (t) => t.slice(11, 16)

  function onMove(event) {
    const box = svgRef.current.getBoundingClientRect()
    const px = ((event.clientX - box.left) / box.width) * W
    const i = Math.round(((px - L) / (W - L - R)) * (points.length - 1))
    setHover(Math.max(0, Math.min(points.length - 1, i)))
  }

  const hp = hover !== null ? points[hover] : null
  const last = [...points].reverse().find((p) => p.value !== null && p.value !== undefined)

  return (
    <figure className="chart">
      <figcaption>
        {title} <span className="muted">({unit})</span>
        <b className="chart-now">{last.value.toFixed(digits)}{unit === '°C' || unit === '%' ? unit : ''}</b>
      </figcaption>
      <div className="chart-box">
        <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title} over time`}
             onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
          {ticks.map((v) => (
            <g key={v}>
              <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="grid" />
              <text x={L - 6} y={y(v) + 4} textAnchor="end" className="axis">{v.toFixed(digits === 0 ? 0 : 1)}</text>
            </g>
          ))}
          {labelIdx.map((i, k) => (
            <text key={k} x={x(i)} y={H - 6} className="axis"
                  textAnchor={k === 0 ? 'start' : k === 2 ? 'end' : 'middle'}>{hh(points[i].time)}</text>
          ))}
          {segments.map((s, k) => <polyline key={k} points={s.join(' ')} className="line" />)}
          {hp && (
            <g>
              <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} className="crosshair" />
              {hp.value !== null && hp.value !== undefined &&
                <circle cx={x(hover)} cy={y(hp.value)} r="5" className="dot" />}
            </g>
          )}
          <rect x={L} y={T} width={W - L - R} height={H - T - B} fill="transparent" />
        </svg>
        {hp && (
          <div className="tooltip" style={{ left: `${(x(hover) / W) * 100}%` }}>
            <span>{hp.time.slice(5, 16)}</span>
            <b>{hp.value === null || hp.value === undefined ? 'no data' : `${hp.value.toFixed(digits)} ${unit}`}</b>
          </div>
        )}
      </div>
    </figure>
  )
}
