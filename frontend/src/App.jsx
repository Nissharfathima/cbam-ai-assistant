import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { sendQuestion, checkHealth } from './api.js'

const SUGGESTIONS = [
  'What is CBAM and why was it introduced?',
  'Which products are covered by CBAM?',
  'Do I need to comply if I import less than 50 tonnes?',
  'When is the first CBAM declaration due?',
  'How are CBAM certificates priced?',
  "What's the default emission value for my CN code?",
]

export default function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [online, setOnline] = useState(null)
  const bottomRef = useRef(null)
  const inputRef = useRef(null)
  const abortRef = useRef(null)

  useEffect(() => {
    checkHealth().then(() => setOnline(true)).catch(() => setOnline(false))
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  async function ask(text) {
    const question = text.trim()
    if (!question || loading) return

    // Previous turns for the backend. Error messages are UI-only, and the
    // API only accepts "user" and "assistant" roles.
   const history = messages
    .filter((m) => m.role === 'user' || m.role === 'assistant')
    .map(({ role, content }) => ({ role, content }))
    .slice(-6)

    setMessages((m) => [...m, { role: 'user', content: question }])
    setInput('')
    setLoading(true)

    const controller = new AbortController()
    abortRef.current = controller

    try {
      const answer = await sendQuestion(question, history, controller.signal)
      setMessages((m) => [...m, { role: 'assistant', content: answer }])
      setOnline(true)
    } catch (err) {
      if (err.name === 'AbortError') {
        setMessages((m) => [...m, { role: 'error', content: 'Request cancelled.' }])
      } else if (err instanceof TypeError) {
        // fetch throws TypeError when the server can't be reached
        setMessages((m) => [
          ...m,
          { role: 'error', content: 'Could not reach the API. Is the FastAPI server running?' },
        ])
        setOnline(false)
      } else {
        setMessages((m) => [...m, { role: 'error', content: err.message }])
      }
    } finally {
      setLoading(false)
      abortRef.current = null
      setTimeout(() => inputRef.current?.focus(), 0)
    }
  }

  function onSubmit(e) {
    e.preventDefault()
    ask(input)
  }

  function onKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      ask(input)
    }
  }

  const statusClass = online === null ? '' : online ? 'ok' : 'down'
  const statusText = online === null ? 'Checking...' : online ? 'API online' : 'API offline'

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          <div className="logo">C</div>
          <div>
            <h1>CBAM AI Assistant</h1>
            <p>Answers grounded in your CBAM documents</p>
          </div>
        </div>
        <div className="header-actions">
          <span className={`status ${statusClass}`}>
            <span className="dot" />
            {statusText}
          </span>
          {messages.length > 0 && (
            <button className="ghost" onClick={() => setMessages([])} disabled={loading}>
              New chat
            </button>
          )}
        </div>
      </header>

      <main className="chat">
        {messages.length === 0 ? (
          <div className="empty">
            <h2>How can I help?</h2>
            <p>Ask a question about CBAM regulations and documents.</p>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => ask(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="messages">
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>
                <div className="bubble">
                  {m.role === 'assistant' ? (
                    <ReactMarkdown>{m.content}</ReactMarkdown>
                  ) : (
                    <p>{m.content}</p>
                  )}
                </div>
              </div>
            ))}
            {loading && (
              <div className="msg assistant">
                <div className="bubble typing">
                  <span />
                  <span />
                  <span />
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        )}
      </main>

      <form className="composer" onSubmit={onSubmit}>
        <textarea
          ref={inputRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Ask about CBAM..."
          rows={1}
          disabled={loading}
          autoFocus
        />
        {loading ? (
          <button type="button" className="send stop" onClick={() => abortRef.current?.abort()}>
            Stop
          </button>
        ) : (
          <button type="submit" className="send" disabled={!input.trim()}>
            Send
          </button>
        )}
      </form>
      <p className="hint">Enter to send - Shift+Enter for a new line</p>
    </div>
  )
}
