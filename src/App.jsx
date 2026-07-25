import { useEffect, useRef, useState } from 'react'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

const RISK_COPY = {
  none: null,
  low: null,
  moderate: 'Moderate distress noticed — crisis-line info added below.',
  high: 'High-risk language detected. A fixed safety response is shown — a real person and real resources, not a generated reply.',
}

function riskToTone(level) {
  if (level === 'high') return 'brick'
  if (level === 'moderate') return 'amber'
  return 'teal'
}

/** Smooth SVG path through mood scores, catmull-rom -> cubic bezier. No axes, no gridlines — an atmosphere, not a spreadsheet. */
function moodPath(scores, width, height) {
  if (scores.length < 2) return ''
  const pad = 10
  const usableW = width - pad * 2
  const usableH = height - pad * 2
  const pts = scores.map((s, i) => {
    const x = pad + (i / (scores.length - 1)) * usableW
    const y = pad + ((1 - s) / 2) * usableH // score in [-1,1] -> y
    return [x, y]
  })
  let d = `M ${pts[0][0]},${pts[0][1]}`
  for (let i = 0; i < pts.length - 1; i++) {
    const [x0, y0] = pts[i === 0 ? i : i - 1]
    const [x1, y1] = pts[i]
    const [x2, y2] = pts[i + 1]
    const [x3, y3] = pts[i + 2 < pts.length ? i + 2 : i + 1]
    const cp1x = x1 + (x2 - x0) / 6
    const cp1y = y1 + (y2 - y0) / 6
    const cp2x = x2 - (x3 - x1) / 6
    const cp2y = y2 - (y3 - y1) / 6
    d += ` C ${cp1x},${cp1y} ${cp2x},${cp2y} ${x2},${y2}`
  }
  return d
}

export default function App() {
  const [sessionId, setSessionId] = useState(null)
  const [messages, setMessages] = useState([]) // {role, text, riskLevel?}
  const [moodScores, setMoodScores] = useState([])
  const [trend, setTrend] = useState('insufficient_data')
  const [latestRisk, setLatestRisk] = useState('none')
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState(null)
  const scrollRef = useRef(null)

  useEffect(() => {
    async function init() {
      try {
        const res = await fetch(`${API_URL}/session`, { method: 'POST' })
        if (!res.ok) throw new Error('session create failed')
        const data = await res.json()
        setSessionId(data.session_id)
      } catch (e) {
        setError('Could not reach the companion service. Is the backend running?')
      }
    }
    init()
  }, [])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages])

  async function sendMessage(e) {
    e.preventDefault()
    const text = input.trim()
    if (!text || !sessionId || sending) return
    setInput('')
    setSending(true)
    setError(null)
    setMessages((m) => [...m, { role: 'user', text }])

    try {
      const res = await fetch(`${API_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, message: text }),
      })
      if (!res.ok) throw new Error('chat failed')
      const data = await res.json()
      setMessages((m) => [...m, { role: 'assistant', text: data.reply, riskLevel: data.risk_level }])
      setMoodScores((prev) => [...prev, data.mood_score])
      setTrend(data.mood_trend)
      setLatestRisk(data.risk_level)
    } catch (e) {
      setError('That message did not get through. You can try sending it again.')
    } finally {
      setSending(false)
    }
  }

  const tone = riskToTone(latestRisk)
  const trendLabel = {
    improving: 'Trending lighter',
    declining: 'Trending heavier',
    stable: 'Holding steady',
    insufficient_data: 'Finding a baseline',
  }[trend]

  return (
    <div className="shell">
      <header className="topbar">
        <div className="topbar-mark">
          <span className="topbar-orb" data-tone={tone} aria-hidden="true" />
          <div>
            <h1>Companion</h1>
            <p>a check-in space, not a clinician</p>
          </div>
        </div>
      </header>

      <main className="layout">
        <section className="chat-pane">
          <div className="chat-scroll" ref={scrollRef}>
            {messages.length === 0 && (
              <div className="empty-state">
                <p className="empty-eyebrow">START HERE</p>
                <p>Say how today's been. There's no wrong way to open.</p>
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`bubble-row ${m.role}`}>
                <div className={`bubble ${m.role} ${m.riskLevel ? `risk-${m.riskLevel}` : ''}`}>
                  {m.text}
                </div>
                {m.riskLevel && RISK_COPY[m.riskLevel] && (
                  <p className={`risk-note tone-${riskToTone(m.riskLevel)}`}>{RISK_COPY[m.riskLevel]}</p>
                )}
              </div>
            ))}
            {sending && (
              <div className="bubble-row assistant">
                <div className="bubble assistant typing" aria-live="polite">
                  <span />
                  <span />
                  <span />
                </div>
              </div>
            )}
          </div>

          {error && <p className="error-banner" role="alert">{error}</p>}

          <form className="composer" onSubmit={sendMessage}>
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={sessionId ? "Type how you're feeling..." : 'Connecting...'}
              disabled={!sessionId}
              aria-label="Message"
            />
            <button type="submit" disabled={!sessionId || !input.trim() || sending}>
              Send
            </button>
          </form>
        </section>

        <aside className="presence-pane">
          <div className="presence-card">
            <p className="eyebrow">PRESENCE</p>
            <div className="orb-wrap">
              <span className="big-orb" data-tone={tone} aria-hidden="true" />
            </div>
            <p className="presence-label" data-tone={tone}>
              {tone === 'brick' ? 'Steady, and listening closely' : tone === 'amber' ? 'Here, and paying attention' : 'Here with you'}
            </p>
          </div>

          <div className="mood-card">
            <p className="eyebrow">MOOD, THIS SESSION</p>
            <svg viewBox="0 0 260 90" className="mood-wave" role="img" aria-label={`Mood trend: ${trendLabel}`}>
              {moodScores.length >= 2 && (
                <path d={moodPath(moodScores, 260, 90)} fill="none" stroke="var(--teal)" strokeWidth="2.5" strokeLinecap="round" />
              )}
              <line x1="0" y1="45" x2="260" y2="45" className="mood-baseline" />
            </svg>
            <p className="trend-label">{trendLabel}</p>
          </div>

          <div className="safety-card">
            <p className="eyebrow">HOW THIS STAYS SAFE</p>
            <ul>
              <li>Every message is screened before anything else runs.</li>
              <li>High-risk language always gets the same fixed response — real crisis resources, never a generated reply.</li>
              <li>A long stretch of heavy turns prompts a nudge toward a licensed professional.</li>
            </ul>
          </div>
        </aside>
      </main>
    </div>
  )
}
