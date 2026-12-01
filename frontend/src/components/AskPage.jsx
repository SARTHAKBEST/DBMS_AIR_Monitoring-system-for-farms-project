import { useEffect, useState } from 'react'
import DataTable from './DataTable.jsx'
import { askAI, getAdvice, getQuickQuestions, runQuickQuestion } from '../api.js'

export default function AskPage({ aiEnabled, model }) {
  const [quick, setQuick] = useState([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [answer, setAnswer] = useState(null)
  const [error, setError] = useState('')
  const [language, setLanguage] = useState('English')
  const [advice, setAdvice] = useState('')

  useEffect(() => { getQuickQuestions().then(setQuick).catch((e) => setError(e.message)) }, [])

  async function run(job) {
    setBusy(true); setError(''); setAnswer(null)
    try { setAnswer(await job()) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const ask = (e) => {
    e.preventDefault()
    run(async () => {
      const r = await askAI(question)
      if (r.error) throw new Error(r.error)
      return { question, answer: r.answer, attempts: r.attempts, result: r.result }
    })
  }
  const runQuick = (q) => run(async () => {
    const r = await runQuickQuestion(q.id)
    return { question: r.question, attempts: [{ sql: r.sql, outcome: 'ok', detail: 'Ready-made query (works without AI)' }], result: r.result }
  })

  async function adviceNow() {
    setBusy(true); setError(''); setAdvice('')
    try { setAdvice((await getAdvice(language)).advice) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  return (
    <>
      <section className="card">
        <h2>1 · Ready-made questions <span className="muted small">(work offline, no AI)</span></h2>
        <div className="chips">
          {quick.map((q) => <button key={q.id} className="chip" disabled={busy} onClick={() => runQuick(q)}>{q.label}</button>)}
        </div>
      </section>

      <section className="card">
        <h2>2 · Ask the database in plain English <span className="muted small">{aiEnabled ? `AI on · ${model}` : 'AI off'}</span></h2>
        {!aiEnabled && <p className="warn">Add your OpenAI key to <code>backend/.env</code> (OPENAI_API_KEY=sk-...) and restart <code>python server.py</code>.</p>}
        <form onSubmit={ask} className="ask">
          <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={500}
                 placeholder="e.g. Show the average AQI of each area today" />
          <button disabled={busy || !aiEnabled || question.trim().length < 3}>{busy ? 'Thinking…' : 'Ask'}</button>
        </form>
        <p className="muted small">The AI writes a SQL SELECT. The backend checks it, runs it READ-ONLY, then the AI explains the result. Try: “Show the AQI of every area”, “Which vehicle area had the worst air today?”, “Average humidity per hour in the cattle shed”</p>
      </section>

      {error && <p className="card warn" role="alert">{error}</p>}

      {answer && (
        <section className="card">
          <h2>Answer</h2>
          <p className="muted">Q: {answer.question}</p>
          {answer.answer && <p className="answer">{answer.answer}</p>}
          {answer.result && <DataTable columns={answer.result.columns} rows={answer.result.rows} />}
          <details open={!answer.result}>
            <summary>SQL used ({answer.attempts.length} {answer.attempts.length === 1 ? 'try' : 'tries'})</summary>
            {answer.attempts.map((a, i) => (
              <div key={i} className="attempt">
                <b>Try {i + 1}: {a.outcome}</b>
                {a.sql && <pre>{a.sql}</pre>}
                {a.detail && <p className="muted small">{a.detail}</p>}
              </div>
            ))}
          </details>
        </section>
      )}

      <section className="card">
        <h2>3 · AI farm advice from the latest readings</h2>
        <div className="ask">
          <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Language">
            <option>English</option><option>Hindi</option><option>Marathi</option>
          </select>
          <button disabled={busy || !aiEnabled} onClick={adviceNow}>{busy ? 'Thinking…' : 'Get advice'}</button>
        </div>
        {advice && <div className="advice">{advice}</div>}
      </section>
    </>
  )
}
