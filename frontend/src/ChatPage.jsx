import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { savePdf } from './pdf.js'
import {
  Mic, Send, Volume2, Square, Copy, Plus, Trash2, Download,
  LoaderCircle, Play, Pause, ThumbsUp, ThumbsDown
} from 'lucide-react'

const KEY = () => `nexus-chats:${localStorage.getItem('nexus-email')}`

const CODES = [
  'en-IN','en-US','en-GB','en-AU','en-CA','en-NZ','en-IE','en-ZA',
  'en-SG','en-PH','en-NG','en-KE','hi-IN','bn-IN','ta-IN','te-IN',
  'mr-IN','gu-IN','kn-IN','ml-IN','pa-IN','or-IN','as-IN','ur-IN',
  'ne-IN','sa-IN','kok-IN','mai-IN','doi-IN','brx-IN','mni-IN',
  'sat-IN','ks-IN','sd-IN'
]

const names = new Intl.DisplayNames(['en'], { type: 'language' })
const LANGS = Object.fromEntries(CODES.map((c) => [c, names.of(c)]))

const IDEAS = [
  'Summarise the uploaded documents',
  'What is the attendance policy?',
  'How do I fix a network problem?'
]

const SMALL_TALK =
  /^\s*(?:(?:hi+|hey+|hello+|yo|hola|namaste)(?:\s+(?:there|nexus|buddy|bro))?[\s,!.?]*)?(?:(?:what'?s\s*up|wass?up|how\s*(?:are|r)\s*(?:you|u)(?:\s+doing)?|how'?s it going|good\s*(?:morning|afternoon|evening|night)|who\s*are\s*you|what can you do|thanks?(?: you)?|bye|nice|great|cool|awesome|good job|well done|how was your day|what are you doing|i(?:'m| am) (?:fine|good)|ok(?:ay)?)(?:\s+nexus)?[\s!.?]*)?$|^\s*(?:नमस्ते|নমস্কার|হ্যালো|হাই|வணக்கம்|నమస్తే|નમસ્તે|ನಮಸ್ಕಾರ|നമസ്കാരം)[\s!.?]*$/i

const chitchat = (q, name) =>
  /thank/i.test(q)
    ? `You’re welcome, ${name}!`
    : /bye|night/i.test(q)
      ? `Goodbye, ${name}. Your chat is saved.`
      : /who are|what can/i.test(q)
        ? 'I’m Nexus. I answer questions from your uploaded documents, by text or voice, and show the evidence.'
        : /how|up|sup/i.test(q)
          ? `Hey ${name}, I’m good, thanks for asking! What would you like to find today?`
          : `Hey ${name}! How can I help you today?`

const newChat = () => ({
  id: crypto.randomUUID(),
  title: 'New chat',
  serverId: null,
  pending: false,
  messages: []
})

const load = () => {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY()))
    return saved?.length ? saved : [newChat()]
  } catch {
    return [newChat()]
  }
}

const sourceName = (s) =>
  typeof s === 'string'
    ? s
    : s?.document_name || s?.original_filename || s?.filename || s?.source || 'Document'

const level = (v) =>
  v >= 0.7
    ? ['High', 'bg-emerald-500/15 text-emerald-500']
    : v >= 0.45
      ? ['Medium', 'bg-amber-500/15 text-amber-500']
      : ['Low', 'bg-rose-500/15 text-rose-500']

const SCRIPTS = [
  [/[\u0980-\u09FF]/, 'bn-IN'],
  [/[\u0900-\u097F]/, 'hi-IN'],
  [/[\u0B80-\u0BFF]/, 'ta-IN'],
  [/[\u0C00-\u0C7F]/, 'te-IN'],
  [/[\u0A80-\u0AFF]/, 'gu-IN'],
  [/[\u0C80-\u0CFF]/, 'kn-IN'],
  [/[\u0D00-\u0D7F]/, 'ml-IN'],
  [/[\u0A00-\u0A7F]/, 'pa-IN'],
  [/[\u0B00-\u0B7F]/, 'or-IN'],
  [/[\u0600-\u06FF]/, 'ur-IN']
]

const detect = (q, chosen) => {
  const hit = SCRIPTS.find(([re]) => re.test(q))

  if (hit?.[1] === 'bn-IN' && (/[\u09F0\u09F1]/.test(q) || chosen === 'as-IN')) {
    return 'as-IN'
  }

  if (!hit) return chosen

  return hit[1] === 'hi-IN' && /^(mr|ne|sa|kok|mai|doi|brx)/.test(chosen)
    ? chosen
    : hit[1]
}

const tidy = (t) =>
  String(t)
    .replace(/[\*＊]+|^#+\s*/gm, '')
    .replace(/\s*[\[(](?:(?:sources?\s*)?S?\d+[,\s]*)+[\])]/gi, '')
    .trim()

// Estimate answer confidence using three signals:
// passage coverage (60%), search relevance (20%), question-word coverage (20%).

const STOP = [
  'what', 'which', 'when', 'where', 'does', 'many', 'much',
  'about', 'there', 'have', 'with', 'this', 'that', 'from',
  'your', 'they', 'their', 'will', 'also'
]

const keys = (t) =>
  [...new Set(
    (t.toLowerCase().match(/\d+|[a-z]{4,}/g) || [])
      .filter((w) => !STOP.includes(w))
      .map((w) => w.slice(0, 5))
  )]

const share = (words, text) =>
  words.length
    ? words.filter((w) => text.toLowerCase().includes(w)).length / words.length
    : 0

const grade = (query, answer, hits) => {
  const said = keys(answer.replace(/[\[(]S?\d+[\])]/g, ''))

  const best = hits.reduce((a, b) =>
    share(said, b.text || '') > share(said, a.text || '') ? b : a
  )

  const search = Math.min(
    1,
    Math.max(0, ((best.relevance_score || 0) - 0.1) / 0.45)
  )

  const lines = (best.text || '')
    .split(/(?<=[.!?])\s+|\n+/)
    .filter((l) => l.trim())

  const rank = lines
    .map((l, i) => [share(said, l) * said.length, i])
    .sort((a, b) => b[0] - a[0])

  const passage = rank
    .slice(0, 2)
    .filter(([n], i) => !i || n >= rank[0][0] * 0.6)
    .map(([, i]) => i)
    .sort((a, b) => a - b)
    .map((i) => lines[i].trim())
    .join(' ')

  const numbers = answer.replace(/[\[(]S?\d+[\])]/g, '').match(/\d+/g) || []
  const checked = numbers.every((n) => (best.text || '').includes(n))

  return {
    passage,
    checked,
    hit: best,
    score: Math.min(
      0.98,
      (
        0.6 * share(said, best.text || '') +
        0.2 * search +
        0.2 * share(keys(query), best.text || '')
      ) * (checked ? 1 : 0.7)
    )
  }
}

const btn =
  'rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white focus-visible:outline-2 focus-visible:outline-violet-400'

export default function ChatPage({ apiUrl, slot, name, onOpen }) {
  const [chats, setChats] = useState(load)
  const [activeId, setActiveId] = useState(() => chats[0].id)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [lang, setLang] = useState('en-IN')
  const [listening, setListening] = useState(false)
  const [notice, setNotice] = useState('')

  const mic = useRef(null)
  const end = useRef(null)

  const chat = chats.find((c) => c.id === activeId) || chats[0]

  useEffect(() => {
    try {
      localStorage.setItem(KEY(), JSON.stringify(chats.slice(0, 200)))
    } catch {
      /* storage full */
    }
  }, [chats])

  useEffect(() => {
    end.current?.scrollIntoView({ block: 'nearest' })
  }, [chat.messages.length, busy])

  useEffect(() => () => mic.current?.abort(), [])

  const [info, setInfo] = useState(null)
  const spoken = useRef(false)

  const post = async (path, body) => {
    const json = body && !(body instanceof FormData)

    const res = await fetch(`${apiUrl}/documents/${path}`, {
      method: 'POST',
      headers: json ? { 'Content-Type': 'application/json' } : {},
      body: json ? JSON.stringify(body) : body
    })

    const data = await res.json()

    if (!res.ok) {
      throw new Error(
        typeof data.detail === 'string' ? data.detail : 'Request failed.'
      )
    }

    return data
  }

  const refresh = () =>
    fetch(`${apiUrl}/documents/status/index`)
      .then((r) => r.json())
      .then(setInfo)
      .catch(() => setNotice('Can’t reach the server.'))

  useEffect(() => {
    refresh()
    window.addEventListener('docs-changed', refresh)

    return () => window.removeEventListener('docs-changed', refresh)
  }, [])

  async function run(label, task) {
    setBusy(true)
    setNotice(label)

    try {
      setNotice(await task())
    } catch (error) {
      setNotice(error.message)
    }

    setBusy(false)
    refresh()
  }

  const update = (id, fn) =>
    setChats((all) => all.map((c) => c.id === id ? fn(c) : c))

  const summarise = () =>
    run('Reading all files…', async () => {
      const { text: summary } = await post('summary/all')

      update(chat.id, (c) => ({
        ...c,
        messages: [...c.messages, { role: 'bot', text: summary }]
      }))

      return ''
    })

  const accent = 'co.in'

  const [player, setPlayer] = useState(null)
  const [stage, setStage] = useState(0)
  const audio = useRef(null)

  useEffect(() => () => audio.current?.pause(), [])

  useEffect(() => {
    if (!busy) return setStage(0)

    const t = setInterval(() => setStage((n) => n + 1), 1500)

    return () => clearInterval(t)
  }, [busy])

  const label = (f) => info?.names?.[f] || f

  const rateAnswer = (i, value) =>
    update(chat.id, (c) => ({
      ...c,
      messages: c.messages.map((m, n) =>
        n === i ? { ...m, feedback: value } : m
      )
    }))

  const stop = () => {
    audio.current?.pause()
    audio.current = null
    setPlayer(null)
  }

  async function play(key, value, code = 'en-IN', rate = 1) {
    if (player?.key === key && audio.current) {
      audio.current.playbackRate = rate

      if (player.paused) audio.current.play()
      else audio.current.pause()

      return setPlayer({ key, paused: !player.paused })
    }

    stop()
    setPlayer({ key, loading: true })
    setNotice('')

    const sentences =
      value.slice(0, 6000).match(/[^.!?।\n]+[.!?।\n]*/g) || [value]

    const parts = sentences.reduce((all, s) => {
      if (all.length && (all.at(-1) + s).length < 220) {
        all[all.length - 1] += s
      } else {
        all.push(s)
      }

      return all
    }, []).filter((p) => /[\p{L}\p{N}]/u.test(p))

    const voice = detect(value, code).split('-')[0]

    const fetchPart = async (text) => {
      const res = await fetch(`${apiUrl}/documents/tts/audio`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, lang: voice, accent })
      })

      if (!res.ok) {
        throw new Error((await res.json()).detail || 'Read aloud failed.')
      }

      return URL.createObjectURL(await res.blob())
    }

    const player_ = new Audio()
    audio.current = player_
    player_.defaultPlaybackRate = rate

    let upcoming

    const playFrom = async (n, source) => {
      try {
        const url = await source

        if (audio.current !== player_) return

        const speed = n ? player_.playbackRate : player_.playbackRate || rate

        player_.src = url
        player_.playbackRate = speed

        if (parts[n + 1]) {
          upcoming = fetchPart(parts[n + 1])
          upcoming.catch(() => {})
        }

        player_.onended = () =>
          parts[n + 1]
            ? playFrom(n + 1, upcoming)
            : setPlayer(null)

        await player_.play()
        setPlayer({ key })
      } catch (error) {
        if (audio.current === player_) {
          setPlayer(null)
          setNotice(error.message)
        }
      }
    }

    player_.playbackRate = rate
    await playFrom(0, fetchPart(parts[0] || value))
  }

  async function send(value = text) {
    const query = value.trim()

    if (!query || busy) return

    const code = detect(query, lang)
    const target = LANGS[code] || 'English'
    const foreign = !code.startsWith('en')
    const voiced = spoken.current

    const { id, pending, title } = chat

    update(id, (c) => ({
      ...c,
      title: title === 'New chat' ? query.slice(0, 40) : title,
      messages: [
        ...c.messages,
        {
          role: 'user',
          text: query,
          voice: voiced,
          lang: target,
          at: Date.now()
        }
      ]
    }))

    setText('')
    setNotice('')
    spoken.current = false

    let reply, extra = {}

    if (SMALL_TALK.test(query)) {
      reply = {
        text: chitchat(query, name),
        status: 'chat'
      }

      if (foreign) {
        reply.text = await post('translate/text', {
          text: reply.text,
          to: code.split('-')[0]
        }).then((r) => r.text).catch(() => reply.text)
      }
    } else {
      setBusy(true)

      const started = performance.now()

      try {
        const english = !foreign
          ? query
          : await post('translate/text', {
              text: query,
              to: 'en'
            }).then((r) => r.text).catch(() => query)

        const res = await fetch(`${apiUrl}/documents/ask`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            query: english,
            top_k: 5,
            conversation_id: chat.serverId,
            ...(pending && { clarification_response: english })
          })
        })

        const data = await res.json()

        if (!res.ok) {
          throw new Error(
            typeof data.detail === 'string'
              ? data.detail
              : 'The question could not be processed.'
          )
        }

        const response = data.response || {}
        const asking = data.status === 'clarification_required'

        const answer =
          response.answer ||
          response.message ||
          data.message ||
          'No answer was produced.'

        const covered =
          ['generated', 'generated_fallback'].includes(data.status) &&
          !/could not find|does not (contain|provide|mention)|do not (contain|provide|mention)|insufficient/i.test(answer)

        const hits = data.retrieval?.results || []

        const graded = covered && hits.length
          ? grade(english, answer, hits)
          : null

        const top = graded?.hit || hits[0]

        extra = {
          serverId: data.conversation_id || chat.serverId,
          pending: asking
        }

        reply = {
          text: tidy(
            (asking && data.clarification?.clarification_question) || answer
          ),

          status: asking
            ? 'clarification'
            : covered
              ? 'answered'
              : data.status === 'generation_failed'
                ? 'failed'
                : 'unanswered',

          type: data.classification?.query_type,
          topic: top?.domain,
          clarified: pending && !asking,

          options: asking
            ? data.clarification?.options || []
            : [],

          // Keep every retrieved document and its relevance score.
          evidence: covered
            ? hits.map((hit) => ({
                file: sourceName(hit),
                text: hit.text || '',
                relevance: Number(
                  hit.relevance_score ?? hit.score ?? 0
                )
              })).filter((item) => item.text || item.file)
            : [],

          // Existing answer confidence calculation.
          score: graded?.score || 0,

          seconds: ((performance.now() - started) / 1000).toFixed(1)
        }

        if (foreign && reply.options.length) {
          reply.options = await Promise.all(
            reply.options.map((o) =>
              post('translate/text', {
                text: o,
                to: code.split('-')[0]
              }).then((r) => r.text).catch(() => o)
            )
          )
        }

        if (response.generation_warning) {
          reply.text +=
            '\n\n(Gemini did not respond, so this is taken directly from the document.)'
        }

        if (foreign) {
          reply.text = await post('translate/text', {
            text: reply.text,
            to: code.split('-')[0]
          })
            .then((r) => tidy(r.text))
            .catch((e) => `${reply.text}\n\n(Could not translate: ${e.message})`)
        }
      } catch (error) {
        reply = {
          text: error instanceof TypeError
            ? 'Can’t reach the server. Check that the backend is running.'
            : error.message,
          failed: true,
          status: 'failed',
          seconds: ((performance.now() - started) / 1000).toFixed(1)
        }
      }

      setBusy(false)
    }

    update(id, (c) => ({
      ...c,
      ...extra,
      messages: [
        ...c.messages,
        {
          role: 'bot',
          tts: code,
          at: Date.now(),
          ...reply
        }
      ]
    }))
  }

  function toggleMic() {
    if (listening) return mic.current?.stop()

    const Recognition =
      window.SpeechRecognition || window.webkitSpeechRecognition

    if (!Recognition) {
      return setNotice('Voice input needs Chrome or Edge.')
    }

    stop()

    const r = new Recognition()
    r.lang = lang
    r.interimResults = true

    r.onresult = (e) => {
      spoken.current = true
      setText([...e.results].map((x) => x[0].transcript).join(''))
    }

    r.onerror = () =>
      setNotice('I couldn’t hear you. Check microphone permission and try again.')

    r.onend = () => setListening(false)

    mic.current = r
    r.start()
    setListening(true)
  }

  function addChat() {
    const c = newChat()
    setChats((all) => [c, ...all])
    setActiveId(c.id)
  }

  function removeChat(id) {
    const rest = chats.filter((c) => c.id !== id)
    const next = rest.length ? rest : [newChat()]

    setChats(next)

    if (id === activeId) {
      setActiveId(next[0].id)
    }
  }

  const download = () =>
    savePdf(
      'Nexus AI conversation',
      chat.messages.map((m) => [
        `${m.role === 'user' ? 'You' : 'Nexus'}${m.at ? ` · ${new Date(m.at).toLocaleString()}` : ''}`,
        m.text +
          (m.evidence?.[0]
            ? `\n\nSource: ${label(m.evidence[0].file)}`
            : '')
      ])
    )

  const side = (
    <div className="mt-3 flex flex-col gap-1">
      <button
        onClick={() => {
          addChat()
          onOpen()
        }}
        disabled={busy}
        className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-sm hover:border-violet-500"
      >
        <Plus size={16} /> New chat
      </button>

      <p className="mt-3 px-2 text-xs font-semibold text-slate-400">
        History
      </p>

      {chats.map((c) => (
        <div
          key={c.id}
          className={`group flex items-center rounded-lg hover:bg-slate-800 ${
            c.id === chat.id ? 'bg-slate-800' : ''
          }`}
        >
          <button
            onClick={() => {
              setActiveId(c.id)
              onOpen()
            }}
            className="flex-1 truncate px-2 py-2 text-left text-sm"
          >
            {c.title}
          </button>

          <button
            onClick={() => removeChat(c.id)}
            disabled={busy}
            aria-label={`Delete ${c.title}`}
            className={`${btn} md:opacity-0 group-hover:opacity-100 focus:opacity-100`}
          >
            <Trash2 size={13} />
          </button>
        </div>
      ))}

      <button
        disabled={busy}
        onClick={() => {
          if (window.confirm('Clear all chat history?')) {
            const c = newChat()
            setChats([c])
            setActiveId(c.id)
          }
        }}
        className="px-2 text-left text-xs text-slate-400 hover:text-rose-400"
      >
        Clear history
      </button>
    </div>
  )

  const composer = (
    <div className="mx-auto w-full max-w-3xl px-4 pb-4">
      {notice && (
        <p role="status" className="mb-1 text-xs text-amber-200">
          {notice}
        </p>
      )}

      <div className="rounded-3xl border border-slate-700 bg-slate-900 p-3 shadow-xl focus-within:border-violet-500">
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) =>
            e.key === 'Enter' && !e.nativeEvent.isComposing && send()
          }
          placeholder={
            listening
              ? 'Listening…'
              : chat.pending
                ? 'Type your clarification'
                : 'Ask anything about your documents'
          }
          aria-label="Your question"
          className="w-full bg-transparent px-2 py-2 text-slate-100 outline-none"
        />

        <div className="flex flex-wrap items-center gap-1">
          <select
            value={lang}
            onChange={(e) => setLang(e.target.value)}
            aria-label="Language"
            className="max-w-40 rounded-lg bg-slate-900 p-1 text-xs text-slate-300"
          >
            {Object.entries(LANGS).map(([code, label]) => (
              <option key={code} value={code}>
                {label}
              </option>
            ))}
          </select>

          <button
            onClick={download}
            disabled={!chat.messages.length}
            aria-label="Download chat"
            className={btn}
          >
            <Download size={16} />
          </button>

          <button
            onClick={toggleMic}
            aria-label={listening ? 'Stop listening' : 'Speak'}
            aria-pressed={listening}
            className={`ml-auto ${
              listening
                ? 'rounded-lg bg-violet-600 p-2 text-white'
                : btn
            }`}
          >
            <Mic size={18} />
          </button>

          <button
            onClick={() => send()}
            disabled={busy || !text.trim()}
            aria-label="Send"
            className="rounded-full bg-violet-600 p-2 text-white disabled:opacity-40"
          >
            <Send size={17} />
          </button>
        </div>
      </div>
    </div>
  )

  const empty = !chat.messages.length

  return (
    <div className={`flex h-full flex-col ${empty ? 'justify-center' : ''}`}>
      {slot && createPortal(side, slot)}

      {empty ? (
        <div className="rise px-4 pb-6 text-center">
          <h2 className="text-3xl font-bold text-slate-100 sm:text-4xl">
            Hello, <span className="grad">{name}</span>
          </h2>

          <p className="mt-2 text-slate-400">
            What would you like to find today?
          </p>
        </div>
      ) : (
        <div className="min-h-0 flex-1 overflow-y-auto" aria-live="polite">
          <div className="mx-auto max-w-3xl space-y-6 p-4">
            {chat.messages.map((m, i) =>
              m.role === 'user' ? (
                <div
                  key={i}
                  className="ml-auto flex w-fit max-w-[85%] items-center gap-1"
                >
                  <button
                    onClick={() =>
                      navigator.clipboard
                        .writeText(m.text)
                        .then(() => setNotice('Question copied.'))
                    }
                    aria-label="Copy question"
                    className={btn}
                  >
                    <Copy size={14} />
                  </button>

                  <p className="whitespace-pre-wrap rounded-3xl bg-slate-800 px-5 py-3 text-[15px] text-slate-100">
                    {m.text}
                  </p>
                </div>
              ) : (
                <div key={i} className="w-full text-[15px] text-slate-200">
                  <p
                    className={`whitespace-pre-wrap leading-6 ${
                      m.failed ? 'text-amber-200' : ''
                    }`}
                  >
                    {m.text}
                  </p>

                  {/* Answer Confidence and Document Relevance */}
                  {m.evidence?.length > 0 && (() => {
                    const [confidenceName, confidenceColour] = level(m.score)

                    return (
                      <div className="mt-3 space-y-2 text-xs">

                        {/* Overall Answer Confidence */}
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-slate-400">
                            Answer Confidence
                          </span>

                          <span
                            className={`rounded-full px-2 py-1 font-semibold ${confidenceColour}`}
                          >
                            {confidenceName} · {Math.round(m.score * 100)}%
                          </span>
                        </div>

                        {/* All Retrieved Documents */}
                        <p className="text-sm font-bold text-slate-100">
                          Evidence 
                        </p>

                        {m.evidence.map((e, n) => {
                          const [relevanceName, relevanceColour] =
                            level(e.relevance)

                          return (
                            <details
                              key={`${e.file}-${n}`}
                              className="rounded-lg border border-slate-700 p-2"
                            >
                              <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2 text-cyan-300">
                                <span className="min-w-0 flex-1 break-words">
                                  Source: {label(e.file)}
                                </span>

                                <span
                                  className={`rounded-full px-2 py-1 font-semibold ${relevanceColour}`}
                                >
                                  Relevance · {Math.round(e.relevance * 100)}% ({relevanceName})
                                </span>
                              </summary>

                              <p className="mt-2 whitespace-pre-wrap text-slate-300">
                                {e.text}
                              </p>
                            </details>
                          )
                        })}
                      </div>
                    )
                  })()}

                  {m.options?.map((o) => (
                    <button
                      key={String(o)}
                      disabled={busy}
                      onClick={() => send(String(o))}
                      className="mt-2 mr-2 rounded-full border border-violet-500 px-3 py-1 text-xs"
                    >
                      {String(o)}
                    </button>
                  ))}

                  <p className="mt-2 text-[11px] text-slate-400">
                    {m.type && (
                      <b className="mr-2 text-violet-300">
                        {m.type.replaceAll('_', ' ')} question
                      </b>
                    )}

                    {m.at && new Date(m.at).toLocaleString()}
                    {m.seconds && ` · ${m.seconds}s`}
                  </p>

                  <div className="mt-1 flex">
                    <button
                      onClick={() =>
                        play(`${chat.id}-${i}`, m.text, m.tts, m.rate || 1)
                      }
                      className={`${btn} flex items-center gap-1 text-xs`}
                    >
                      {player?.key === `${chat.id}-${i}` ? (
                        player.loading ? (
                          <>
                            <LoaderCircle size={14} className="animate-spin" />
                            Loading
                          </>
                        ) : player.paused ? (
                          <>
                            <Play size={14} /> Resume
                          </>
                        ) : (
                          <>
                            <Pause size={14} /> Pause
                          </>
                        )
                      ) : (
                        <>
                          <Volume2 size={14} /> Read aloud
                        </>
                      )}
                    </button>

                    {player?.key?.startsWith(`${chat.id}-`) && (
                      <button
                        onClick={stop}
                        aria-label="Stop"
                        className={btn}
                      >
                        <Square size={14} />
                      </button>
                    )}

                    {[1, 2].map((r) => (
                      <button
                        key={r}
                        onClick={() => {
                          update(chat.id, (c) => ({
                            ...c,
                            messages: c.messages.map((x, n) =>
                              n === i ? { ...x, rate: r } : x
                            )
                          }))

                          if (player?.key === `${chat.id}-${i}` && audio.current) {
                            audio.current.defaultPlaybackRate = r
                            audio.current.playbackRate = r
                          }
                        }}
                        aria-pressed={(m.rate || 1) === r}
                        aria-label={`Reading speed ${r}x`}
                        className={`rounded-lg px-2 text-xs ${
                          (m.rate || 1) === r
                            ? 'bg-violet-600 text-white'
                            : 'text-slate-400 hover:bg-slate-800'
                        }`}
                      >
                        {r}x
                      </button>
                    ))}

                    <button
                      onClick={() =>
                        navigator.clipboard
                          .writeText(m.text)
                          .then(() => setNotice('Answer copied.'))
                      }
                      aria-label="Copy answer"
                      className={btn}
                    >
                      <Copy size={14} />
                    </button>

                    <button
                      onClick={() => rateAnswer(i, 'up')}
                      aria-label="Helpful"
                      className={`${btn} ${
                        m.feedback === 'up' ? '!text-emerald-500' : ''
                      }`}
                    >
                      <ThumbsUp size={14} />
                    </button>

                    <button
                      onClick={() => rateAnswer(i, 'down')}
                      aria-label="Not helpful"
                      className={`${btn} ${
                        m.feedback === 'down' ? '!text-rose-500' : ''
                      }`}
                    >
                      <ThumbsDown size={14} />
                    </button>
                  </div>
                </div>
              )
            )}

            {busy && (
              <div role="status" className="flex items-center gap-3 text-sm">
                <span className="flex gap-1">
                  {[0, 1, 2].map((n) => (
                    <i
                      key={n}
                      className="h-2 w-2 animate-bounce rounded-full bg-violet-400"
                      style={{ animationDelay: `${n * 0.15}s` }}
                    />
                  ))}
                </span>

                <span className="shimmer">
                  {[
                    'Understanding your question',
                    'Searching your documents',
                    'Reading the evidence',
                    'Writing the answer'
                  ][Math.min(stage, 3)]}…
                </span>
              </div>
            )}

            <div ref={end} />
          </div>
        </div>
      )}

      {composer}

      {empty && (
        <div className="mx-auto flex max-w-3xl flex-wrap justify-center gap-2 px-4">
          {IDEAS.map((idea) => (
            <button
              key={idea}
              disabled={busy}
              onClick={() => send(idea)}
              className="lift rounded-full border border-slate-700 px-4 py-2 text-sm hover:border-violet-500"
            >
              {idea}
            </button>
          ))}

          <button
            disabled={busy}
            onClick={summarise}
            className="lift rounded-full border border-slate-700 px-4 py-2 text-sm hover:border-violet-500"
          >
            Summarise all files
          </button>
        </div>
      )}
    </div>
  )
}