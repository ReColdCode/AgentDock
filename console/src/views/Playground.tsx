import { useEffect, useRef, useState } from 'react'
import { getAgents, getSessions, getSession, renameSession, deleteSession, chatSSE } from '../api'
import type { AgentMeta, SessionMeta } from '../api'

/**
 * 会话中心（P1）：会话列表/历史全部来自服务端（agentdock 库唯一真相源）。
 * 握手：新对话先选 agent → 首条消息不带 session_id → SSE 首事件返回 id → 后续携带。
 * 渲染三类消息：user/assistant 气泡 + tool 等宽小条（工具名+参数）。
 */

const ICONS = ['🛒', '📊', '🤖', '🔬', '📝']

type UiMsg =
  | { k: 'user'; text: string }
  | { k: 'bot'; text: string; icon: string }
  | { k: 'tool'; name: string; args?: Record<string, unknown> }

export default function Playground() {
  const [agents, setAgents] = useState<AgentMeta[]>([])
  const [sessions, setSessions] = useState<SessionMeta[]>([])
  const [curId, setCurId] = useState<string | null>(null)   // 当前会话（服务端 id）
  const [draftAgent, setDraftAgent] = useState<string | null>(null) // 新对话草稿：未发首条前无会话
  const [msgs, setMsgs] = useState<UiMsg[]>([])
  const [pickOpen, setPickOpen] = useState(false)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const msgsRef = useRef<HTMLDivElement>(null)

  const refreshList = () => getSessions().then(r => setSessions(r.items)).catch(() => {})
  useEffect(() => { refreshList(); getAgents().then(setAgents).catch(() => {}) }, [])
  useEffect(() => { msgsRef.current?.scrollTo(0, msgsRef.current.scrollHeight) })

  const iconOf = (name: string) => {
    const i = agents.findIndex(a => a.name === name)
    return ICONS[(i < 0 ? 0 : i) % ICONS.length]
  }
  // 会话绑定 agent：当前会话用它自己的 agent；草稿用所选 agent
  const activeAgent = curId ? sessions.find(s => s.id === curId)?.agent ?? draftAgent : draftAgent
  const agentMeta = agents.find(a => a.name === activeAgent)

  function openSession(id: string) {
    setCurId(id); setDraftAgent(null); setPickOpen(false)
    getSession(id).then(d => {
      setMsgs(d.messages.map(m =>
        m.role === 'user' ? { k: 'user', text: m.content }
          : m.role === 'assistant' ? { k: 'bot', text: m.content, icon: iconOf(d.agent) }
            : { k: 'tool', name: m.tool_name ?? '?', args: m.tool_args ?? undefined }))
    }).catch(() => setMsgs([]))
  }

  function newDraft(agentName: string) {
    setCurId(null); setDraftAgent(agentName); setMsgs([]); setPickOpen(false)
  }

  async function send() {
    const q = input.trim()
    if (!q || busy || !activeAgent) return
    setInput(''); setBusy(true)
    setMsgs(m => [...m, { k: 'user', text: q }])
    let sid = curId
    let botText = ''
    let botIcon = iconOf(activeAgent)
    try {
      for await (const ev of chatSSE(activeAgent, q, sid ?? undefined)) {
        if (ev.session && !sid) {
          sid = ev.session           // 首事件握手：拿到服务端会话 id
          setCurId(sid)
        }
        if (ev.tool) setMsgs(m => [...m, { k: 'tool', name: ev.tool!, args: ev.args }])
        if (ev.delta) {
          botText += ev.delta
          setMsgs(m => {
            const copy = [...m]
            const last = copy[copy.length - 1]
            if (last?.k === 'bot' && last.icon === botIcon) copy[copy.length - 1] = { k: 'bot', text: botText, icon: botIcon }
            else copy.push({ k: 'bot', text: botText, icon: botIcon })
            return copy
          })
        }
      }
      refreshList()                  // 标题/活跃时间以服务端为准
    } catch (e) {
      setMsgs(m => [...m, { k: 'bot', text: `出错：${e}`, icon: '⚠️' }])
    }
    setBusy(false)
  }

  return (
    <div className="chat-wrap">
      <div className="sess-pane">
        <button className="newsess" onClick={() => setPickOpen(o => !o)}>＋ 新对话</button>
        <div className="sess-list">
          {sessions.map(s => (
            <div key={s.id} className={`sess-item ${s.id === curId ? 'on' : ''}`}
              onClick={() => openSession(s.id)}>
              <span className="si">{iconOf(s.agent)}</span>
              <div style={{ minWidth: 0, flex: 1 }}>
                <b>{s.title}</b>
                <small>{s.agent}</small>
              </div>
              <span className="srow-acts">
                <button title="重命名" onClick={e => { e.stopPropagation(); const t = prompt('新标题', s.title); if (t?.trim()) renameSession(s.id, t.trim()).then(refreshList).catch(() => {}) }}>✎</button>
                <button title="删除" onClick={e => { e.stopPropagation(); if (confirm(`删除会话「${s.title}」？消息将一并删除。`)) { deleteSession(s.id).then(() => { if (curId === s.id) { setCurId(null); setMsgs([]) } refreshList() }).catch(() => {}) } }}>🗑</button>
              </span>
            </div>
          ))}
          {sessions.length === 0 && <div style={{ padding: 12, fontSize: 12.5, color: 'var(--faint)' }}>
            还没有对话，点上方按钮开始</div>}
        </div>
      </div>

      <div className="chat-pane" style={{ position: 'relative' }}>
        <div className="agentbar">
          <div className="ai">{activeAgent ? iconOf(activeAgent) : '❔'}</div>
          <div>
            <b>{activeAgent ?? '选择智能体'}</b>
            <div className="model">{agentMeta ? `${agentMeta.runtime} · ${agentMeta.tools.length} 个工具` : draftAgent === null ? '' : '…'}</div>
          </div>
          <button className="switchbtn" onClick={() => setPickOpen(o => !o)}>切换智能体 ▾</button>
        </div>

        {pickOpen && (
          <div className="pick" style={{ position: 'absolute', right: 40, top: 70 }}>
            {agents.map(a => (
              <button key={a.name} className="pick-item" onClick={() => newDraft(a.name)}>
                <span style={{ fontSize: 18 }}>{iconOf(a.name)}</span>
                <span><b>{a.name}</b><small>{a.runtime} · {a.tools.length} 个工具</small></span>
              </button>
            ))}
          </div>
        )}

        <div className="msgs" ref={msgsRef}>
          {msgs.map((m, i) => m.k === 'tool' ? (
            <div key={i} className="toolev"><span className="ok">✓</span> {m.name}{m.args && Object.keys(m.args).length > 0 ? ` ${JSON.stringify(m.args)}` : ''}</div>
          ) : m.k === 'user' ? (
            <div key={i} className="msg user">
              <div className="avatar">🧑</div>
              <div style={{ minWidth: 0 }}>
                <div className="name">你</div>
                <div className="body">{m.text}</div>
              </div>
            </div>
          ) : (
            <div key={i} className="msg">
              <div className="avatar">{m.icon}</div>
              <div style={{ minWidth: 0 }}>
                <div className="name">{activeAgent}</div>
                <div className="body">{m.text}</div>
              </div>
            </div>
          ))}
          {msgs.length === 0 && <div className="empty" style={{ margin: 'auto' }}>
            <b>{activeAgent ? '开始一次对话' : '先选择智能体'}</b>
            {activeAgent ? '直接输入问题，或切换智能体' : '点右上角「切换智能体」'}
          </div>}
        </div>

        <form className="chat-foot" onSubmit={e => { e.preventDefault(); send() }}>
          <input value={input} onChange={e => setInput(e.target.value)}
            placeholder={activeAgent ? '问点什么…' : '先选择智能体开始新对话'} disabled={!activeAgent || busy} />
          <button className="btn primary" type="submit" disabled={!activeAgent || busy}>
            {busy ? '回答中…' : '发送'}
          </button>
        </form>
      </div>
    </div>
  )
}
