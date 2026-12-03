import { useEffect, useRef, useState } from 'react'
import { getAgents, chatSSE } from '../api'
import type { AgentMeta } from '../api'

/** 会话归属智能体：新对话先选 agent；列表项带图标；agentbar 常驻当前标识。 */
interface Msg { who: 'user' | 'bot'; text: string; agentIcon?: string }
interface Session { agentIdx: number; title: string; msgs: Msg[] }

const ICONS = ['🛒', '📊', '🤖', '🔬', '📝']

export default function Playground() {
  const [agents, setAgents] = useState<AgentMeta[]>([])
  const [sessions, setSessions] = useState<Session[]>([])
  const [cur, setCur] = useState(0)
  const [pickOpen, setPickOpen] = useState(false)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const msgsRef = useRef<HTMLDivElement>(null)

  useEffect(() => { getAgents().then(setAgents).catch(() => {}) }, [])
  useEffect(() => { msgsRef.current?.scrollTo(0, msgsRef.current.scrollHeight) })

  const agent = agents[sessions[cur]?.agentIdx ?? 0]
  const icon = (i: number) => ICONS[i % ICONS.length]

  function newSession(agentIdx: number) {
    setSessions(s => [{ agentIdx, title: '新对话', msgs: [] }, ...s])
    setCur(0); setPickOpen(false)
  }

  async function send() {
    const q = input.trim(); if (!q || busy || !agent) return
    setInput(''); setBusy(true)
    setSessions(s => {
      const copy = [...s]
      const sess = { ...copy[cur], title: copy[cur].msgs.length === 0 ? q.slice(0, 16) : copy[cur].title }
      sess.msgs = [...sess.msgs, { who: 'user', text: q }]
      copy[cur] = sess
      return copy
    })
    let botText = ''
    try {
      for await (const ev of chatSSE(agent.name, q)) {
        setSessions(s => {
          const copy = [...s]
          const msgs = [...copy[cur].msgs]
          if (ev.tool) msgs.push({ who: 'bot', text: `🔧 ${ev.tool}`, agentIcon: 'tool' })
          if (ev.delta) {
            if (botText === '' && ev.delta) msgs.push({ who: 'bot', text: '', agentIcon: icon(copy[cur].agentIdx) })
            botText += ev.delta
            msgs[msgs.length - 1] = { who: 'bot', text: botText, agentIcon: icon(copy[cur].agentIdx) }
          }
          copy[cur] = { ...copy[cur], msgs }
          return copy
        })
      }
    } catch (e) {
      setSessions(s => {
        const copy = [...s]
        copy[cur] = { ...copy[cur], msgs: [...copy[cur].msgs, { who: 'bot', text: `出错：${e}` }] }
        return copy
      })
    }
    setBusy(false)
  }

  const sess = sessions[cur]

  return (
    <div className="chat-wrap">
      <div className="sess-pane">
        <button className="newsess" onClick={() => setPickOpen(o => !o)}>＋ 新对话</button>
        <div className="sess-list">
          {sessions.map((s, i) => (
            <div key={i} className={`sess-item ${i === cur ? 'on' : ''}`}
              onClick={() => setCur(i)}>
              <span className="si">{icon(s.agentIdx)}</span>
              <div style={{ minWidth: 0 }}>
                <b>{s.title}</b>
                <small>{agents[s.agentIdx]?.name ?? '…'}</small>
              </div>
            </div>
          ))}
          {sessions.length === 0 && <div style={{ padding: 12, fontSize: 12.5, color: 'var(--faint)' }}>
            还没有对话，点上方按钮开始</div>}
        </div>
      </div>

      <div className="chat-pane">
        <div className="agentbar">
          <div className="ai">{icon(sess?.agentIdx ?? 0)}</div>
          <div>
            <b>{agent?.name ?? '选择智能体'}</b>
            <div className="model">{agent ? `${agent.runtime} · ${agent.tools.length} 个工具` : ''}</div>
          </div>
          <button className="switchbtn" onClick={() => setPickOpen(o => !o)}>切换智能体 ▾</button>
        </div>

        {pickOpen && (
          <div className="pick" style={{ position: 'absolute', right: 40, top: 70 }}>
            {agents.map((a, i) => (
              <button key={a.name} className="pick-item" onClick={() => newSession(i)}>
                <span style={{ fontSize: 18 }}>{icon(i)}</span>
                <span><b>{a.name}</b><small>{a.runtime} · {a.tools.length} 个工具</small></span>
              </button>
            ))}
          </div>
        )}

        <div className="msgs" ref={msgsRef}>
          {sess?.msgs.map((m, i) => m.agentIcon === 'tool' ? (
            <div key={i} className="toolev"><span className="ok">✓</span> {m.text.replace('🔧 ', '')}</div>
          ) : (
            <div key={i} className={`msg ${m.who === 'user' ? 'user' : ''}`}>
              <div className="avatar">{m.who === 'user' ? '🧑' : m.agentIcon}</div>
              <div style={{ minWidth: 0 }}>
                <div className="name">{m.who === 'user' ? '你' : agent?.name}</div>
                <div className="body">{m.text}</div>
              </div>
            </div>
          ))}
          {!sess && <div className="empty" style={{ margin: 'auto' }}><b>开始一次对话</b>先选择智能体</div>}
        </div>

        <form className="chat-foot" onSubmit={e => { e.preventDefault(); send() }}>
          <input value={input} onChange={e => setInput(e.target.value)}
            placeholder={sess ? '问点什么…' : '先新建对话并选择智能体'} disabled={!sess || busy} />
          <button className="btn primary" type="submit" disabled={!sess || busy}>
            {busy ? '回答中…' : '发送'}
          </button>
        </form>
      </div>
    </div>
  )
}
