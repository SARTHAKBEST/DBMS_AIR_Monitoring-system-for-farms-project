// Shows any SQL result: columns = ['a','b'], rows = [[1,2],[3,4]]
export default function DataTable({ columns, rows }) {
  if (!rows || rows.length === 0) return <p className="muted">No rows.</p>
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>{columns.map((c) => <th key={c}>{c.replaceAll('_', ' ').replace(/\baqi\b/i, 'AQI')}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{row.map((v, j) => <td key={j}>{v === null ? '—' : String(v)}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
