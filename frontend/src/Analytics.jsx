
import { useState } from 'react'
import { savePdf } from './pdf.js'

const card = 'rounded-2xl border border-slate-800 bg-slate-900 p-4'
const field = 'rounded-lg bg-slate-800 px-2 py-1 text-sm'
const tally = (list) => list.reduce((all, k) => ({ ...all, [k]: (all[k] || 0) + 1 }), {})
const band = (r) => r.status !== 'answered' ? 'none' : r.score >= 0.7 ? 'high' : r.score >= 0.45 ? 'medium' : 'low'

const COLORS = ['#7c5cff', '#22c55e', '#f59e0b', '#ef4444', '#0ea5e9', '#ec4899', '#14b8a6', '#a3a3a3']
const top = (data) => Object.entries(data).sort((a, b) => b[1] - a[1]).slice(0, 8)
const Card = ({ title, empty, children }) => <section className={card}><h2 className="mb-3 font-semibold">{title}</h2>{empty ? <p className="text-sm text-slate-400">No data for these filters.</p> : children}</section>

function Donut({ title, data, colorMap = {} }) {
  const rows = top(data)
  const total = rows.reduce((n, [, v]) => n + v, 0)
  const stops = rows.map(([k, v], i) => {
    const from = rows.slice(0, i).reduce((n, r) => n + r[1], 0)
    const color = colorMap[k] || COLORS[i]
    return `${color} ${(from / total) * 100}% ${((from + v) / total) * 100}%`
  })

  return (
    <Card title={title} empty={!total}>
      <div className="flex flex-wrap items-center gap-4">
        <div className="flex h-36 w-36 shrink-0 items-center justify-center rounded-full" style={{ background: `conic-gradient(${stops.join(',')})` }}>
          <span className="flex h-24 w-24 items-center justify-center rounded-full bg-slate-900 text-2xl font-bold">{total}</span>
        </div>
        <ul className="text-xs">
          {rows.map(([k, v], i) => (
            <li key={k} className="mb-1 flex items-center gap-2">
              <i className="h-3 w-3 rounded-sm" style={{ background: colorMap[k] || COLORS[i] }} />
              {k}: <b>{v}</b> ({Math.round((v / total) * 100)}%)
            </li>
          ))}
        </ul>
      </div>
    </Card>
  )
}

function Columns({ title, data, ordered }) {
  const rows = ordered ? Object.entries(data) : top(data)
  const max = Math.max(1, ...rows.map(([, v]) => v))
  return (
    <Card title={title} empty={!rows.length}>
      <div className="flex h-44 items-stretch gap-3 border-b border-slate-700">
        {rows.map(([k, v], i) => (
          <div key={k} className="flex min-w-0 flex-1 flex-col items-center justify-end">
            <b className="text-xs">{v}</b>
            <div className="w-full max-w-12 rounded-t-md" style={{ height: `${(v / max) * 80}%`, background: COLORS[i] }} />
          </div>
        ))}
      </div>
      <div className="mt-1 flex gap-3">{rows.map(([k]) => <span key={k} title={k} className="min-w-0 flex-1 truncate text-center text-xs text-slate-400">{k}</span>)}</div>
    </Card>
  )
}

function Trend({ title, points }) {
  const max = Math.max(1, ...points.map(([, v]) => v))
  const xy = points.map(([, v], i) => [points.length > 1 ? 10 + (i / (points.length - 1)) * 280 : 150, 100 - (v / max) * 80])
  const line = xy.map(([x, y], i) => i ? `C ${(xy[i - 1][0] + x) / 2} ${xy[i - 1][1]}, ${(xy[i - 1][0] + x) / 2} ${y}, ${x} ${y}` : `M ${x} ${y}`).join(' ')
  return (
    <Card title={title} empty={!points.length}>
      <svg viewBox="0 0 300 110" className="w-full">
        {points.length > 1 && <path d={`${line} L 290 100 L 10 100 Z`} fill="#7c5cff" opacity=".18" />}
        <path d={line} fill="none" stroke="#7c5cff" strokeWidth="2" />
        {xy.map(([x, y], i) => <g key={i}><circle cx={x} cy={y} r="3" fill="#a78bfa" /><text x={x} y={y - 7} textAnchor="middle" fontSize="8" fill="currentColor">{points[i][1]}</text></g>)}
      </svg>
      <p className="flex justify-between text-xs text-slate-400"><span>{points[0]?.[0]}</span><span>{points.length > 1 && points.at(-1)[0]}</span></p>
    </Card>
  )
}

const TONE = {
  high: 'font-semibold text-emerald-500',
  medium: 'font-semibold text-yellow-500',
  low: 'font-semibold text-red-500',
  answered: 'font-semibold text-emerald-500',
  unanswered: 'font-semibold text-rose-500',
  failed: 'font-semibold text-rose-500',
  clarification: 'font-semibold text-sky-500'
}

export default function Analytics() {
  const email = localStorage.getItem('nexus-email')
  const [since, setSince] = useState(() => Number(localStorage.getItem(`nexus-reset:${email}`)) || 0)
  const [f, setF] = useState({ days: '30', type: '', status: '', conf: '', input: '' })
  const [search, setSearch] = useState('')
  const [attention, setAttention] = useState(false)
  const [page, setPage] = useState(0)
  const [now, setNow] = useState(() => Date.now())
  const [note, setNote] = useState('')
  const [stars, setStars] = useState(5)
  const [feedback, setFeedback] = useState(() => JSON.parse(localStorage.getItem(`nexus-feedback:${email}`) || '[]'))

  const all = JSON.parse(localStorage.getItem(`nexus-chats:${email}`) || '[]').flatMap((c) => c.messages.map((q, i) => {
    const a = c.messages[i + 1]
    return q.role === 'user' && a?.status && a.status !== 'chat' ? { q: q.text, at: q.at || 0, voice: q.voice, lang: q.lang, ...a, text: a.text } : null
  }).filter(Boolean))

  const rows = all.filter((r) => r.at > since && r.at > now - f.days * 864e5 && (!f.type || r.type === f.type) && (!f.status || r.status === f.status) && (!f.conf || band(r) === f.conf) && (!f.input || (r.voice ? 'voice' : 'typed') === f.input)).sort((a, b) => b.at - a.at)

  const count = (test) => rows.filter(test).length
  const pct = (n, d = rows.length) => d ? `${Math.round((n / d) * 100)}%` : 'n/a'
  const answered = rows.filter((r) => r.status === 'answered')
  const times = rows.map((r) => Number(r.seconds) || 0).sort((a, b) => a - b)
  const bad = (r) => r.status === 'unanswered' || r.status === 'failed' || band(r) === 'low'

  const stats = [
    ['Questions', rows.length],
    ['Resolution rate', pct(answered.length)],
    ['Unanswered', count((r) => r.status === 'unanswered')],
    ['Low confidence', count((r) => band(r) === 'low')],
    ['Clarifications', pct(count((r) => r.status === 'clarification'))],
    ['Average confidence', answered.length ? pct(answered.reduce((n, r) => n + r.score, 0), answered.length) : 'n/a'],
    ['Response time', times.length ? `${(times.reduce((a, b) => a + b, 0) / times.length).toFixed(1)}s` : 'n/a'],
    ['Voice questions', pct(count((r) => r.voice))]
  ]

  const gaps = top(tally(rows.filter(bad).map((r) => r.q)))
  const listed = rows.filter((r) => (!attention || bad(r)) && r.q.toLowerCase().includes(search.toLowerCase()))
  const pages = Math.max(1, Math.ceil(listed.length / 8))
  const current = Math.min(page, pages - 1)
  const head = ['When', 'Question', 'Type', 'Topic', 'Status', 'Confidence', 'Best score']
  const cells = (r) => [new Date(r.at).toLocaleString(), r.q, r.type || '', r.topic || '', r.status, band(r), r.evidence?.[0]?.score?.toFixed(3) || '']

  function csv() {
    const safe = (v) => `"${String(v).replace(/^[=+@-]/, "'$&").replaceAll('"', '""')}"`
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob(['\ufeff' + [head, ...listed.map(cells)].map((r) => r.map(safe).join(',')).join('\n')], { type: 'text/csv' }))
    a.download = 'nexus-analytics.csv'
    a.click()
  }

  function submitFeedback() {
    if (!note.trim()) return
    const list = [{ at: Date.now(), stars, note: note.trim() }, ...feedback]
    localStorage.setItem(`nexus-feedback:${email}`, JSON.stringify(list))
    setFeedback(list)
    setNote('')
  }

  function reset() {
    if (!window.confirm('Reset analytics? Your chats are kept, but past questions stop counting.')) return
    const t = Date.now()
    localStorage.setItem(`nexus-reset:${email}`, t)
    setSince(t)
    setNow(t)
    localStorage.removeItem(`nexus-feedback:${email}`)
    setFeedback([])
  }

  const pick = (key, label, options) => <select aria-label={label} className={field} value={f[key]} onChange={(e) => { setF({ ...f, [key]: e.target.value }); setPage(0) }}>{key !== 'days' && <option value="">{label}: All</option>}{options.map(([v, n]) => <option key={v} value={v}>{n || v}</option>)}</select>

  return (
    <div className="h-full space-y-3 overflow-y-auto">
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm text-slate-400">Usage, answer quality and knowledge gaps from your questions in this browser.</p>
        <button onClick={reset} className="lift shrink-0 rounded-lg border border-rose-500 px-3 py-1 text-sm text-rose-500 hover:bg-rose-500 hover:text-white">Reset analytics data</button>
      </div>

      <div className="flex flex-wrap gap-2">
        {pick('days', 'Period', [[7, 'Last 7 days'], [30, 'Last 30 days'], [365, 'Last year']])}
        {pick('type', 'Type', [['factual'], ['procedural'], ['comparative'], ['ambiguous']])}
        {pick('status', 'Status', [['answered'], ['unanswered'], ['clarification'], ['failed']])}
        {pick('conf', 'Confidence', [['high'], ['medium'], ['low']])}
        {pick('input', 'Input', [['typed'], ['voice']])}
        <button onClick={csv} className="rounded-lg bg-violet-600 px-3 py-1 text-sm text-white">Export CSV</button>
        <button onClick={() => savePdf('Nexus AI analytics', [['Summary', stats.map((s) => s.join(': ')).join('\n')], ...listed.map((r) => [r.q, `${cells(r).join(' | ')}\n${r.text}`])])} className="rounded-lg bg-violet-600 px-3 py-1 text-sm text-white">Export PDF</button>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{stats.map(([k, v]) => <div key={k} className={`lift ${card}`}><p className="text-xs text-slate-400">{k}</p><p className="text-xl font-bold text-violet-300">{v}</p></div>)}</div>

      <div className="grid gap-3 lg:grid-cols-2">
        <Trend title="Questions over time" points={Object.entries(tally(rows.map((r) => new Date(r.at).toLocaleDateString()).reverse()))} />

        <Donut
          title="Answer confidence"
          data={tally(answered.map(band))}
          colorMap={{
            high: '#22c55e',
            medium: '#f59e0b',
            low: '#ef4444'
          }}
        />

        <Columns title="By question type" data={tally(rows.map((r) => r.type || 'unknown'))} />
        <Columns title="Confidence of recent answers (%)" data={Object.fromEntries(answered.slice(0, 8).reverse().map((r, i) => [`${i + 1}. ${r.q}`, Math.round(r.score * 100)]))} ordered />
        <Columns title="Response time of recent questions (s)" data={Object.fromEntries(rows.slice(0, 8).reverse().map((r, i) => [`${i + 1}. ${r.q}`, Number(r.seconds)]))} ordered />
        <Columns title="By topic" data={tally(rows.map((r) => r.topic || 'General'))} />
        <Donut title="How questions were resolved" data={tally(rows.map((r) => r.status === 'clarification' ? 'Clarification requested' : r.clarified ? 'Clarified' : r.status))} />

        <section className={card}>
          <h2 className="mb-2 font-semibold">Frequently asked questions</h2>
          {!rows.length && <p className="text-sm text-slate-400">No data for these filters.</p>}
          <ul className="max-h-64 overflow-y-auto text-sm">{[...new Set(rows.map((r) => r.q))].map((q) => <li key={q} className="border-t border-slate-800 py-2">{q}</li>)}</ul>
        </section>

        <Donut title="Languages" data={tally(rows.map((r) => r.lang || 'English'))} />
        <Donut title="Voice reliability" data={tally(rows.filter((r) => r.voice).map((r) => r.status))} />

        <Donut
          title="Answer feedback"
          data={tally(rows.filter((r) => r.feedback).map((r) => r.feedback === 'up' ? 'Approved' : 'Rejected'))}
          colorMap={{
            Approved: '#22c55e',
            Rejected: '#ef4444'
          }}
        />
      </div>

      <section className={card}>
        <h2 className="font-semibold">Knowledge gaps</h2>
        <p className="mb-2 text-xs text-slate-400">Questions the documents did not answer well. Consider uploading material that covers them.</p>
        {gaps.length ? gaps.map(([t, n]) => <p key={t} className="border-t border-slate-800 py-1 text-sm">{t} <span className="text-slate-400">· asked {n}×</span></p>) : <p className="text-sm">No gaps in this period.</p>}
      </section>

      <div className="grid gap-3 lg:grid-cols-2">
        {[['up', 'Approved answers', 'text-emerald-500'], ['down', 'Rejected answers', 'text-red-500']].map(([v, title, tone]) => (
          <section key={v} className={card}>
            <h2 className={`mb-2 font-semibold ${tone}`}>{title}</h2>
            {!rows.some((r) => r.feedback === v) && <p className="text-sm text-slate-400">None yet.</p>}
            <div className="max-h-56 overflow-y-auto">{rows.filter((r) => r.feedback === v).map((r, i) => <details key={i} className="border-t border-slate-800 py-1 text-sm"><summary>{r.q}</summary><p className="text-slate-400">{r.text}</p></details>)}</div>
          </section>
        ))}
      </div>

      <section className={card}>
        <h2 className="mb-2 font-semibold">Your feedback</h2>
        <div className="flex gap-1">{[1, 2, 3, 4, 5].map((n) => <button key={n} onClick={() => setStars(n)} aria-label={`${n} stars`} className={`text-2xl ${n <= stars ? 'text-yellow-500' : 'text-slate-700'}`}>★</button>)}</div>
        <textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} rows={3} placeholder="Tell us what worked and what did not" aria-label="Your feedback" className="my-2 w-full rounded-lg bg-slate-950 p-2 text-sm" />
        <button onClick={submitFeedback} disabled={!note.trim()} className="lift rounded-lg bg-violet-600 px-4 py-1.5 text-sm text-white disabled:opacity-40">Submit feedback</button>
        {feedback.map((f) => <p key={f.at} className="mt-2 border-t border-slate-800 pt-2 text-sm"><span className="text-yellow-500">{'★'.repeat(f.stars)}</span> {f.note} <span className="text-xs text-slate-400">· {new Date(f.at).toLocaleString()}</span></p>)}
      </section>

      <section className={card}>
        <div className="mb-2 flex flex-wrap items-center gap-3">
          <h2 className="font-semibold">Question log</h2>
          <input className={field} placeholder="Search questions" aria-label="Search questions" value={search} onChange={(e) => { setSearch(e.target.value); setPage(0) }} />
          <label className="text-xs"><input type="checkbox" checked={attention} onChange={(e) => { setAttention(e.target.checked); setPage(0) }} /> Needs attention only</label>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead><tr>{head.map((h) => <th key={h} className="p-2 text-slate-400">{h}</th>)}</tr></thead>
            <tbody>{listed.slice(current * 8, current * 8 + 8).map((r, i) => <tr key={i} className="border-t border-slate-800">{cells(r).map((v, n) => <td key={n} className={`p-2 ${n === 4 || n === 5 ? TONE[v] || '' : ''}`}>{v}</td>)}</tr>)}</tbody>
          </table>
        </div>

        <div className="mt-2 flex items-center gap-3 text-xs">
          <button disabled={!current} onClick={() => setPage(current - 1)} className="disabled:opacity-40">Previous</button>
          <span>{listed.length} questions · Page {current + 1} of {pages}</span>
          <button disabled={current >= pages - 1} onClick={() => setPage(current + 1)} className="disabled:opacity-40">Next</button>
        </div>
      </section>
    </div>
  )
}
