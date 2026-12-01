// Colour + icon + word, so the status is clear even for colour-blind people.
const STYLES = {
  GOOD: { icon: '✓', text: 'Good' },
  MODERATE: { icon: '!', text: 'Moderate' },
  POOR: { icon: '▲', text: 'Poor' },
  DANGER: { icon: '✕', text: 'Danger' },
  WARMING_UP: { icon: '…', text: 'Warming up' },
}

export default function StatusBadge({ status }) {
  const s = STYLES[status] || { icon: '?', text: 'No data' }
  return (
    <span className={`badge badge-${(status || 'none').toLowerCase()}`}>
      <span className="badge-icon" aria-hidden="true">{s.icon}</span>{s.text}
    </span>
  )
}
