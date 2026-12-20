import { useEffect, useMemo, useRef, useState } from 'react'
import { Activity, ArrowDown, ArrowUpRight, BarChart3, Check, ChevronDown, CircleHelp, Command, Database, FileClock, LockKeyhole, LogOut, MessageSquarePlus, Plus, Send, ShieldCheck, Sparkles, Table2, X } from 'lucide-react'

const api = async (path, options = {}, token) => {
  const response = await fetch(path, { ...options, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers } })
  if (!response.ok) {
    let message = 'Something went wrong. Please try again.'
    try { message = (await response.json()).detail || message } catch { /* keep fallback */ }
    throw new Error(message)
  }
  return response.json()
}

const examples = [
  { icon: '↗', title: 'Order trends', prompt: 'Show me order totals by day for January 2025' },
  { icon: '◷', title: 'Revenue snapshot', prompt: 'Break down invoice revenue by status' },
  { icon: '⌕', title: 'Find a customer', prompt: 'Find customer alex.morgan' },
]

function App() {
  const [identities, setIdentities] = useState([])
  const [identity, setIdentity] = useState(null)
  const [token, setToken] = useState('')
  const [catalog, setCatalog] = useState({})
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [showPeople, setShowPeople] = useState(false)
  const [activeTab, setActiveTab] = useState('table')
  const [expandedSql, setExpandedSql] = useState(true)
  const bottomRef = useRef(null)
  const inputRef = useRef(null)
  const roleName = identity?.role?.replace('_', ' ')

  useEffect(() => { api('/v1/demo-identities').then(setIdentities).catch(e => setError(e.message)) }, [])
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [messages, busy])

  async function login(person) {
    setError('')
    try {
      const result = await api(`/v1/demo-login/${person.id}`, { method: 'POST' })
      setToken(result.access_token)
      setIdentity(result.identity)
      setMessages([])
      setShowPeople(false)
      const tools = await api('/v1/catalog', {}, result.access_token)
      setCatalog(tools)
    } catch (e) { setError(e.message) }
  }

  function logout() {
    setToken(''); setIdentity(null); setMessages([]); setCatalog({}); setShowPeople(false)
  }

  async function send(text = input) {
    const prompt = text.trim()
    if (!prompt || busy || !token) return
    setInput(''); setError(''); setBusy(true)
    const id = crypto.randomUUID()
    setMessages(prev => [...prev, { id: `${id}-user`, type: 'user', text: prompt }, { id, type: 'result', prompt, pending: true }])
    try {
      const result = await api('/v1/query', { method: 'POST', body: JSON.stringify({ prompt }), headers: { 'X-Request-Id': id } }, token)
      setMessages(prev => prev.map(message => message.id === id ? { ...message, pending: false, result } : message))
    } catch (e) {
      setMessages(prev => prev.map(message => message.id === id ? { ...message, pending: false, error: e.message } : message))
    } finally { setBusy(false); inputRef.current?.focus() }
  }

  const starterTitle = useMemo(() => identity?.tenant_id === 'org_b' ? 'Contoso workspace' : 'Northwind workspace', [identity])
  if (!identity) return <Login identities={identities} onLogin={login} error={error} />

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><BarChart3 size={19} strokeWidth={2.4} /></div><span>northstar<span className="brand-dot">.</span></span></div>
      <button className="new-chat" onClick={() => { setMessages([]); setInput(''); inputRef.current?.focus() }}><MessageSquarePlus size={16} /> New conversation <span>⌘ K</span></button>
      <div className="side-label">WORKSPACE</div>
      <div className="workspace"><div className="workspace-icon"><Database size={15} /></div><div><b>{starterTitle}</b><small>Analytics workspace</small></div><ChevronDown size={14} className="muted-icon" /></div>
      <div className="side-label recent-label">RECENT</div>
      {messages.length ? <button className="history-item" onClick={() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' })}><MessageSquarePlus size={15} /> {messages.find(m => m.type === 'user')?.text?.slice(0, 25) || 'Current conversation'}</button> : <div className="empty-history">Your conversations will appear here.</div>}
      <div className="side-bottom">
        <div className="secure-card"><div className="secure-icon"><ShieldCheck size={16} /></div><div><b>Your data is protected</b><span>Queries stay within your access</span></div></div>
        <button className="profile" onClick={() => setShowPeople(true)}><div className="avatar small-avatar">{identity.initials}</div><div className="profile-copy"><b>{identity.name}</b><span>{identity.title}</span></div><ChevronDown size={15} /></button>
      </div>
    </aside>

    <main className="main-area">
      <header className="topbar"><div className="breadcrumb"><span>Analytics</span><span className="crumb-slash">/</span><b>{messages.length ? 'Conversation' : 'Ask your data'}</b></div><div className="top-right"><span className="access-pill"><span className="green-dot" /> {roleName}</span><button className="icon-button" title="Help"><CircleHelp size={17} /></button></div></header>
      <div className="conversation">
        {!messages.length ? <section className="welcome">
          <div className="welcome-orb"><Sparkles size={21} /></div>
          <div className="eyebrow">YOUR DATA, IN PLAIN ENGLISH</div>
          <h1>What would you like<br />to <em>know?</em></h1>
          <p>Ask a question about your analytics. I’ll find the answer and show you exactly how I got there.</p>
          <div className="suggestion-grid">{examples.filter((_, i) => i !== 2 || catalog.support_customer_lookup).map(item => <button className="suggestion" key={item.title} onClick={() => send(item.prompt)}><span className="suggestion-icon">{item.icon}</span><span><b>{item.title}</b><small>{item.prompt}</small></span><ArrowUpRight size={15} className="suggestion-arrow" /></button>)}</div>
          <div className="scope-note"><LockKeyhole size={13} /> Your view is scoped to <b>{identity.tenant_id === 'org_a' ? 'Northwind Analytics' : 'Contoso Services'}</b> based on your access.</div>
        </section> : <div className="message-list">
          {messages.map(message => message.type === 'user' ? <div className="user-row" key={message.id}><div className="user-bubble">{message.text}</div><div className="avatar message-avatar">{identity.initials}</div></div> : <div className="answer" key={message.id}><div className="assistant-mark"><Sparkles size={15} /></div><div className="answer-content">
            {message.pending ? <div className="thinking"><span className="loader" /> Thinking through your question…</div> : message.error ? <div className="error-box"><b>Couldn’t complete that query</b><span>{message.error}</span></div> : message.result?.outcome === 'CHAT' || message.result?.outcome === 'REFUSED_READ_ONLY' ? <div className="answer-text">{message.result.answer}</div> : message.result?.outcome === 'AMBIGUOUS_QUERY' ? <div className="answer-text">I need a little more detail to answer that. Could you be more specific about what you’d like to see?</div> : message.result?.outcome === 'REFUSED_UNAUTHORIZED' ? <div className="error-box"><b>This data isn’t available for your role</b><span>Your access is limited to the tools shown in your workspace.</span></div> : message.result?.outcome !== 'OK' ? <div className="error-box"><b>Couldn’t complete that query</b><span>{message.result?.decision_code || message.result?.outcome || 'Please try again.'}</span></div> : <><div className="answer-text">{message.result.answer}</div><ResultCard result={message.result} activeTab={activeTab} setActiveTab={setActiveTab} expandedSql={expandedSql} setExpandedSql={setExpandedSql} /></>}
          </div></div>)}<div ref={bottomRef} /></div>}
      </div>
      <div className="composer-wrap"><form className="composer" onSubmit={e => { e.preventDefault(); send() }}><div className="composer-top"><Sparkles size={15} /><span>Ask Northstar</span><span className="composer-role">{identity.role.replace('_', ' ')}</span></div><textarea ref={inputRef} rows="1" value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} placeholder="Ask a question about your data…" disabled={busy} /><div className="composer-bottom"><span><kbd>↵</kbd> to send <span className="hint-sep">·</span> <kbd>shift</kbd> + <kbd>↵</kbd> for a new line</span><button className="send-button" type="submit" disabled={!input.trim() || busy}>{busy ? <span className="button-spinner" /> : <Send size={15} />}</button></div></form><div className="composer-caption"><ShieldCheck size={12} /> Answers are generated from the data you’re allowed to access.</div></div>
    </main>
    {showPeople && <div className="modal-backdrop" onMouseDown={e => e.target === e.currentTarget && setShowPeople(false)}><div className="people-modal"><div className="modal-head"><div><div className="modal-kicker">DEMO ACCESS</div><h2>Switch workspace identity</h2></div><button className="icon-button" onClick={() => setShowPeople(false)}><X size={18} /></button></div><p>Choose a demo user to see how role and tenant access change the available data.</p><div className="people-list">{identities.map(person => <button className={`person-option ${person.id === identity.id ? 'selected' : ''}`} onClick={() => login(person)} key={person.id}><div className="avatar">{person.initials}</div><span><b>{person.name}</b><small>{person.title} · {person.tenant_id === 'org_a' ? 'Northwind' : 'Contoso'}</small></span>{person.id === identity.id ? <Check size={16} /> : <ArrowUpRight size={15} />}</button>)}</div><button className="logout-button" onClick={logout}><LogOut size={15} /> Sign out</button></div></div>}
  </div>
}

function Login({ identities, onLogin, error }) {
  const [loading, setLoading] = useState('')
  const choose = async person => { setLoading(person.id); await onLogin(person); setLoading('') }
  return <div className="login-page"><div className="login-left"><div className="brand login-brand"><div className="brand-mark"><BarChart3 size={19} strokeWidth={2.4} /></div><span>northstar<span className="brand-dot">.</span></span></div><div className="login-copy"><div className="eyebrow">ANALYTICS, MADE HUMAN</div><h1>Good questions<br />find <em>better answers.</em></h1><p>Explore your business data with a secure analytics assistant built around your team’s access.</p><div className="login-proof"><span><ShieldCheck size={16} /> Role-aware by design</span><span><Activity size={16} /> Live analytics</span></div></div><div className="login-footer">NORTHSTAR ANALYTICS <span>·</span> PRIVATE BY DESIGN</div></div><div className="login-right"><div className="login-card"><div className="card-eyebrow">WELCOME BACK</div><h2>Choose your workspace</h2><p>Sign in as a demo identity to explore Northstar.</p><div className="identity-list">{identities.map(person => <button className="identity-option" key={person.id} onClick={() => choose(person)} disabled={!!loading}><div className="avatar">{person.initials}</div><span><b>{person.name}</b><small>{person.title}</small></span>{loading === person.id ? <span className="button-spinner dark" /> : <ArrowUpRight size={16} />}</button>)}</div>{error && <div className="login-error">{error}</div>}<div className="demo-note"><LockKeyhole size={14} /><span>Demo identities use synthetic data and scoped access.</span></div></div></div></div>
}

function ResultCard({ result, activeTab, setActiveTab, expandedSql, setExpandedSql }) {
  const rows = result?.rows || []
  const columns = rows.length ? Object.keys(rows[0]) : []
  const [copied, setCopied] = useState(false)
  async function copySql() { try { await navigator.clipboard.writeText(result?.sql || ''); setCopied(true); setTimeout(() => setCopied(false), 1500) } catch { /* clipboard may be unavailable */ } }
  return <div className="result-card"><div className="result-head"><div><div className="result-eyebrow"><span className="success-dot" /> QUERY COMPLETE</div><h3>{rows.length ? `${rows.length} ${rows.length === 1 ? 'result' : 'results'}` : 'No matching results'}</h3></div><div className="result-head-right"><span className="latency"><Activity size={13} /> {result?.attempts || 1} {result?.attempts === 1 ? 'pass' : 'passes'}</span><button className="export-button" onClick={() => navigator.clipboard?.writeText(JSON.stringify(rows, null, 2))}><ArrowDown size={14} /> Export</button></div></div>
    <div className="result-tabs"><button className={activeTab === 'table' ? 'active' : ''} onClick={() => setActiveTab('table')}><Table2 size={14} /> Results</button><button className={activeTab === 'sql' ? 'active' : ''} onClick={() => setActiveTab('sql')}><Command size={14} /> SQL</button><span className="hash-label">SQL hash · {(result?.sql_hash || '').slice(0, 10)}</span></div>
    {activeTab === 'table' ? rows.length ? <div className="table-scroll"><table><thead><tr>{columns.map(col => <th key={col}>{col.replaceAll('_', ' ')}</th>)}</tr></thead><tbody>{rows.map((row, i) => <tr key={i}>{columns.map(col => <td key={col}>{row[col] === null ? <span className="null-value">null</span> : typeof row[col] === 'number' && col.includes('amount') || typeof row[col] === 'number' && col.includes('revenue') ? `$${Number(row[col]).toLocaleString(undefined, { minimumFractionDigits: 2 })}` : String(row[col])}</td>)}</tr>)}</tbody></table></div> : <div className="no-results">No rows matched this question. Try a different date range or filter.</div> : <div className="sql-panel"><div className="sql-panel-top"><span><span className="sql-dot" /> PostgreSQL · read only</span><button onClick={copySql}>{copied ? <Check size={13} /> : <Plus size={13} />}{copied ? 'Copied' : 'Copy SQL'}</button></div><pre><code>{result?.sql || '-- No SQL returned for this response'}</code></pre></div>}
    {result?.sql && activeTab === 'table' && <div className="inline-sql"><button onClick={() => setExpandedSql(!expandedSql)}><ChevronDown size={14} className={expandedSql ? '' : 'closed'} /> View generated SQL</button>{expandedSql && <pre>{result.sql}</pre>}</div>}
    <div className="result-foot"><span><ShieldCheck size={13} /> Tenant scoped · Read only</span><span>PostgreSQL <span className="foot-dot">·</span> <span className="hash-label">{(result?.sql_hash || '').slice(0, 12)}</span></span></div>
  </div>
}

export default App
