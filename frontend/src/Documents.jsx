import { useEffect, useState } from 'react'
import { Upload, Trash2, LoaderCircle } from 'lucide-react'

async function call(apiUrl, path, options) {
  const res = await fetch(`${apiUrl}/documents/${path}`, options)
  const data = await res.json()
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Request failed.')
  return data
}
const changed = () => window.dispatchEvent(new Event('docs-changed'))

export function UploadBox({ apiUrl }) {
  const [active, setActive] = useState(0)
  const [items, setItems] = useState([])
  const [error, setError] = useState('')
  useEffect(() => {
    const clearUploadList = () => { setItems([]); setError('') }
    window.addEventListener('docs-cleared', clearUploadList)
    return () => window.removeEventListener('docs-cleared', clearUploadList)
  }, [])
  async function upload(files) {
    if (!files.length) return
    setActive((n) => n + 1); setError('')
    const batch = files.map((file) => ({ id: crypto.randomUUID(), file, name: file.name, status: 'Waiting', chunks: 0 }))
    const mark = (id, patch) => setItems((list) => list.map((x) => x.id === id ? { ...x, ...patch } : x))
    setItems((list) => [...batch, ...list].slice(0, 8))
    for (const { id, file } of batch) {
      try {
        mark(id, { status: 'Indexing…' })
        const form = new FormData()
        form.append('file', file)
        const { document: doc } = await call(apiUrl, 'upload', { method: 'POST', body: form })
        await call(apiUrl, 'names/save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ stored: doc.stored_filename, original: file.name }) })
        changed()
        await call(apiUrl, `${encodeURIComponent(doc.stored_filename)}/process`, { method: 'POST' })
        const s = await call(apiUrl, 'status/index')
        mark(id, { status: 'Done', chunks: s.indexed[doc.stored_filename] || 0 })
      } catch (e) { mark(id, { status: 'Failed' }); setError(e.message) }
      changed()
    }
    setActive((n) => n - 1)
  }
  const done = items.filter((x) => x.status === 'Done')
  const busy = active > 0

  return (
    <div className="mt-3 text-xs">
      <label onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); upload([...e.dataTransfer.files]) }} className="lift flex min-h-44 flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-slate-700 p-4 text-center hover:border-violet-500">
        {busy ? <LoaderCircle size={32} className="animate-spin text-violet-300" /> : <Upload size={32} />}
        <b className="text-sm">{busy ? 'Uploading… you can add more' : 'Drop files here or browse'}</b>
        <span className="text-slate-400">PDF, DOCX, TXT or CSV</span>
        {items.length > 0 && <span className="font-semibold text-emerald-500">{done.length} of {items.length} files · {done.reduce((n, x) => n + x.chunks, 0)} chunks</span>}
        {items.map((x) => <span key={x.id} className="w-full truncate text-slate-300">{x.name}: {x.status === 'Done' ? `${x.chunks} chunks` : x.status}</span>)}
        <input type="file" multiple accept=".pdf,.docx,.txt,.csv" className="sr-only" onChange={(e) => { upload([...e.target.files]); e.target.value = '' }} />
      </label>
      {items.length > 0 && <label className="lift mt-2 block rounded-lg bg-violet-600 py-2 text-center text-sm font-semibold text-white">Upload more files<input type="file" multiple accept=".pdf,.docx,.txt,.csv" className="sr-only" onChange={(e) => { upload([...e.target.files]); e.target.value = '' }} /></label>}
      {error && <p role="alert" className="mt-1 text-amber-200">{error}</p>}
    </div>
  )
}

export default function Documents({ apiUrl }) {
  const [info, setInfo] = useState(null)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const refresh = () => call(apiUrl, 'status/index').then(setInfo).catch((e) => setMessage(e.message))
  useEffect(() => {
    refresh()
    window.addEventListener('docs-changed', refresh)
    return () => window.removeEventListener('docs-changed', refresh)
  }, [])
  async function act(task) {
    setBusy(true); setMessage('')
    try { await task() } catch (e) { setMessage(e.message) }
    setBusy(false); changed()
  }
  async function clearDocumentHistory() {
    if (!window.confirm('Clear all document history? This permanently deletes every uploaded document and its indexed data.')) return
    setBusy(true)
    setMessage('')
    try {
      await call(apiUrl, 'history/clear', { method: 'DELETE' })
      setInfo({ history: [], documents: [], names: {}, indexed: {}, files: 0 })
      setMessage('Document history and uploaded files cleared successfully.')
      window.dispatchEvent(new Event('docs-cleared'))
      changed()
    } catch (e) {
      setMessage(e.message)
    } finally {
      setBusy(false)
    }
  }
  const rows = info?.history || []
  const active = rows.filter((r) => !r.removed)
  const time = (t) => new Date(t * 1000).toLocaleString()

  return (
    <div className="mx-auto h-full max-w-5xl space-y-4 overflow-y-auto p-4">
      <div className="grid grid-cols-3 gap-3">
        {[['Stored files', active.length], ['Chunks', active.reduce((n, r) => n + r.chunks, 0)], ['Total uploads', rows.length]].map(([k, v]) => <div key={k} className="rounded-2xl border border-slate-800 bg-slate-900 p-4"><p className="text-xs text-slate-400">{k}</p><p className="text-2xl font-bold text-violet-300">{v}</p></div>)}
      </div>
      <button disabled={busy} onClick={clearDocumentHistory} className="flex items-center gap-2 rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm font-semibold text-red-300 transition hover:bg-red-500/20 disabled:cursor-not-allowed disabled:opacity-50"><Trash2 size={15} />Clear Document History</button>
      {message && <p role="status" className="text-sm text-amber-200">{message}</p>}
      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-slate-400"><tr>{['File', 'Type', 'Uploaded', 'Chunks', 'Status', ''].map((h) => <th key={h} className="p-3">{h}</th>)}</tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-t border-slate-800">
                <td className="p-3"><span className="block max-w-xs truncate" title={r.name}>{r.name}</span></td><td className="p-3">{r.type}</td><td className="p-3">{time(r.uploaded)}</td><td className="p-3">{r.chunks}</td>
                <td className={`p-3 ${r.removed ? 'text-slate-400' : r.chunks ? 'text-emerald-500' : 'text-amber-200'}`}>{r.removed ? `Deleted ${time(r.removed)}` : r.chunks ? 'Chunked' : 'Not chunked'}</td>
                <td className="p-3">{!r.removed && <button aria-label={`Delete ${r.name}`} disabled={busy} onClick={() => window.confirm(`Delete ${r.name}?`) && act(() => call(apiUrl, `file/${encodeURIComponent(r.id)}`, { method: 'DELETE' }))}><Trash2 size={16} /></button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {info && !rows.length && <p className="p-4 text-sm text-slate-400">No documents yet. Upload one from the sidebar.</p>}
      </div>
    </div>
  )
}
