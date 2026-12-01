// Shows any SQL result: columns = ['date','time','area',...], rows = [[...], [...]]
// download="file.csv" adds a "Download CSV" button (opens in Excel).

const nice = (c) => c.replaceAll('_', ' ').replace(/\baqi\b/i, 'AQI')

function toCsv(columns, rows) {
  const cell = (v) => {
    const s = v === null || v === undefined ? '' : String(v)
    return /[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s
  }
  return [columns.map(nice), ...rows].map((r) => r.map(cell).join(',')).join('\r\n')
}

export default function DataTable({ columns, rows, download }) {
  if (!rows || rows.length === 0) return <p className="muted">No rows.</p>

  function save() {
    const blob = new Blob([toCsv(columns, rows)], { type: 'text/csv' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = download
    link.click()
    URL.revokeObjectURL(link.href)
  }

  return (
    <>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>{columns.map((c) => <th key={c} className={/(^|_)(date|time)$/.test(c) ? 'col-time' : ''}>{nice(c)}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>{row.map((v, j) => <td key={j}>{v === null ? '—' : String(v)}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      {download && <button type="button" className="chip csv" onClick={save}>⬇ Download CSV</button>}
    </>
  )
}
