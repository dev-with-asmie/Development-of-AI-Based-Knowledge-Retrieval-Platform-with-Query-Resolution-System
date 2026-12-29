import { useState } from 'react'
import { Layers, MessageSquare, ArrowRight, FileUp, ShieldCheck, Mic, BarChart3 } from 'lucide-react'

const CARDS = [[FileUp, 'Upload anything', 'PDF, Word, text and CSV files become one searchable knowledge base.'],
  [ShieldCheck, 'Verified by evidence', 'Document answers show matching passages and a confidence level.'],
  [Mic, 'Speak or type', 'Ask in your language. Voice support depends on your browser.'],
  [BarChart3, 'Analytics', 'Charts of your questions, confidence and history, with CSV and PDF export.']]
export const Logo = () => <span className="flex items-center gap-2 text-xl font-bold"><span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-cyan-500 text-white"><Layers size={20} /></span><span className="grad">Nexus AI</span></span>

export default function Landing({ onStart, signedIn }) {
  const [glow, setGlow] = useState(false)
  const explore = () => {
    document.getElementById('features').scrollIntoView({ behavior: 'smooth', block: 'center' })
    setGlow(true)
    setTimeout(() => setGlow(false), 3000)
  }
  return (
    <div className="grid-bg h-full overflow-y-auto text-slate-200">
      <header className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-800 bg-slate-950/80 px-6 py-3 backdrop-blur">
        <Logo />
        <div className="flex gap-2 text-sm font-semibold">
          {signedIn ? <button onClick={() => onStart('login')} className="lift rounded-lg bg-violet-600 px-4 py-2 text-white">Open workspace</button> : <>
            <button onClick={() => onStart('login')} className="rounded-lg border border-slate-700 px-4 py-2 hover:border-violet-500">Login</button>
            <button onClick={() => onStart('signup')} className="lift rounded-lg bg-violet-600 px-4 py-2 text-white">Sign Up</button></>}
        </div>
      </header>
      <section className="rise mx-auto flex min-h-[80%] max-w-4xl flex-col items-center justify-center px-4 py-16 text-center">
        <p className="mb-5 rounded-full border border-slate-700 px-4 py-1 text-xs text-slate-400">Development of AI-Based Knowledge Retrieval Platform with Query Resolution System</p>
        <h1 className="text-4xl leading-tight font-extrabold text-slate-100 sm:text-6xl">Search &amp; Resolve <span className="grad">Any Query From Your Documents</span> In Seconds</h1>
        <p className="mt-6 max-w-xl text-lg leading-8 text-slate-400">Upload your files, ask by text or voice, and get answers with the evidence behind them.</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3 font-semibold">
          <button onClick={() => onStart('signup')} className="lift flex items-center gap-2 rounded-lg bg-violet-600 px-6 py-3 text-white"><MessageSquare size={18} /> Start Asking <ArrowRight size={18} /></button>
          <button onClick={explore} className="lift rounded-lg bg-slate-900 px-6 py-3">Explore Features</button>
        </div>
      </section>
      <section id="features" className="mx-auto grid max-w-5xl gap-4 px-4 pb-16 sm:grid-cols-2 lg:grid-cols-4">
        {CARDS.map(([Icon, title, body]) => <article key={title} className={`lift rounded-2xl border bg-slate-900 p-6 hover:border-violet-500 ${glow ? 'glow border-violet-500' : 'border-slate-800'}`}><Icon className="mb-3 text-violet-300" /><h2 className="font-bold">{title}</h2><p className="mt-1 text-sm text-slate-400">{body}</p></article>)}
      </section>
    </div>
  )
}
