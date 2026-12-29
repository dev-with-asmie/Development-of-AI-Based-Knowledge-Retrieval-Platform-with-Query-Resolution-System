import { useState } from 'react'
import { MessageSquare, BarChart3, PanelLeft, FileText } from 'lucide-react'
import ChatPage from './ChatPage.jsx'
import Analytics from './Analytics.jsx'
import Documents, { UploadBox } from './Documents.jsx'
import Landing, { Logo } from './Landing.jsx'

const API = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8001'
const read = (k) => localStorage.getItem(k)
const rawFetch = window.fetch.bind(window)
window.fetch = async (url, options = {}) => {
  if (!String(url).startsWith(API)) return rawFetch(url, options)
  const res = await rawFetch(url, { ...options, headers: { ...options.headers, Authorization: `Bearer ${read('nexus-token')}` } })
  if (res.status === 401 && !String(url).includes('/auth/')) { localStorage.removeItem('nexus-token'); location.reload() }
  return res
}
const applyTheme = (light) => { document.documentElement.classList.toggle('light', light); localStorage.setItem('nexus-light', light ? '1' : '') }
applyTheme(!!read('nexus-light'))
const pill = 'rounded-full border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:border-violet-500'
const field = 'mb-3 w-full rounded-xl bg-slate-950 px-4 py-2 text-slate-100 outline-violet-500'

export default function Shell() {
  const [token, setToken] = useState(read('nexus-token'))
  const [light, setLight] = useState(!!read('nexus-light'))
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [page, setPage] = useState('AI Chat')
  const [slot, setSlot] = useState(null)
  const [open, setOpen] = useState(() => window.innerWidth >= 768)
  const [error, setError] = useState('')
  const [landing, setLanding] = useState(true)
  const theme = <button className={pill} onClick={() => { applyTheme(!light); setLight(!light) }}>{light ? 'Dark mode' : 'Light mode'}</button>

  async function submit(e) {
    e.preventDefault(); setError('')
    try {
      const res = await fetch(`${API}/auth/${mode}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form) })
      const data = await res.json()
      if (!res.ok) return setError(typeof data.detail === 'string' ? data.detail : 'Enter a valid email and a password of 8 or more characters.')
      localStorage.setItem('nexus-token', data.token); localStorage.setItem('nexus-email', data.email); localStorage.setItem('nexus-name', data.name); setToken(data.token)
    } catch { setError('Can’t reach the server. Is the backend running?') }
  }

  const name = read('nexus-name') || 'there'
  if (landing) return <Landing signedIn={!!token} onStart={(m) => { setMode(m); setLanding(false) }} />
  if (token) return (
    <div className="flex h-full bg-slate-950 text-slate-200">
      {open && <aside className="flex w-72 shrink-0 flex-col gap-1 border-r border-slate-800 bg-slate-900 p-3 max-md:absolute max-md:inset-y-0 max-md:z-20">
        <button onClick={() => setLanding(true)} className="mb-3 px-2 text-left"><Logo /></button>
        {[['AI Chat', MessageSquare], ['Documents', FileText], ['Analytics', BarChart3]].map(([n, Icon]) => <button key={n} onClick={() => { setPage(n); if (window.innerWidth < 768) setOpen(false) }} className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${page === n ? 'bg-violet-600 text-white' : 'hover:bg-slate-800'}`}><Icon size={17} />{n}</button>)}
        <div className="min-h-0 flex-1 overflow-y-auto"><UploadBox apiUrl={API} /><div ref={setSlot} /></div>
        <div className="flex items-center gap-2 border-t border-slate-800 pt-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-violet-600 font-bold text-white">{name[0].toUpperCase()}</span>
          <span className="flex-1 truncate text-sm font-semibold">{name}</span>
          <button className="rounded-lg px-2 py-1 text-xs hover:bg-slate-800" onClick={() => { localStorage.removeItem('nexus-token'); setToken(null); setLanding(true) }}>Log out</button>
        </div>
      </aside>}
      {open && <button aria-label="Close menu" onClick={() => setOpen(false)} className="fixed inset-0 z-10 bg-black/50 md:hidden" />}
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-800 px-4 py-2">
          <button onClick={() => setOpen(!open)} aria-label="Toggle sidebar" className="rounded-lg p-2 hover:bg-slate-800"><PanelLeft size={18} /></button>
          <b className="text-sm">{page}</b>
          {theme}
        </header>
        <div className="min-h-0 flex-1">
          <div className={page === 'AI Chat' ? 'h-full' : 'hidden'}><ChatPage apiUrl={API} slot={slot} name={name} onOpen={() => setPage('AI Chat')} /></div>
          {page === 'Documents' && <Documents apiUrl={API} />}
          {page === 'Analytics' && <div className="mx-auto h-full max-w-5xl p-4"><Analytics /></div>}
        </div>
      </main>
    </div>
  )
  return (
    <main className="grid-bg relative flex min-h-full items-center justify-center overflow-hidden bg-slate-950 p-4">
      <div className="blob top-0 left-0 bg-violet-600" /><div className="blob right-0 bottom-0 bg-cyan-500" />
      <form key={mode} onSubmit={submit} className="rise relative w-full max-w-sm rounded-2xl border border-slate-800 bg-slate-900 p-6">
        <button type="button" onClick={() => setLanding(true)} className="mb-4 text-sm text-slate-400 hover:text-violet-300">← Home</button>
        <h1 className="display mb-1 bg-gradient-to-r from-violet-400 to-cyan-400 bg-clip-text text-3xl font-bold text-transparent">Nexus AI</h1>
        <p className="mb-5 text-sm text-slate-400">{mode === 'login' ? 'Log in to your workspace' : 'Create your account'}</p>
        {mode === 'signup' && <input className={field} required placeholder="Your name" aria-label="Your name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}
        <input className={field} type="email" required placeholder="Email" aria-label="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <input className={field} type="password" required minLength={8} placeholder="Password (8+ characters)" aria-label="Password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        {error && <p role="alert" className="mb-3 text-sm text-amber-200">{error}</p>}
        <button className="w-full rounded-xl bg-violet-600 py-2 text-white">{mode === 'login' ? 'Log in' : 'Sign up'}</button>
        <div className="mt-4 flex items-center justify-between">
          <button type="button" className="text-sm text-cyan-300" onClick={() => { setMode(mode === 'login' ? 'signup' : 'login'); setError('') }}>{mode === 'login' ? 'Create an account' : 'I have an account'}</button>
          {theme}
        </div>
      </form>
    </main>
  )
}
