import { useEffect, useState } from 'react'
import { getAgents, getTools } from '../api'
import type { AgentMeta, ToolMeta } from '../api'
import AgentDrawer from '../components/AgentDrawer'

const ICONS = ['🛒', '📊', '🤖', '🔬', '📝']

export default function Agents({ onChat }: { onChat: () => void }) {
  const [agents, setAgents] = useState<AgentMeta[]>([])
  const [tools, setTools] = useState<ToolMeta[]>([])
  const [editing, setEditing] = useState<string | null>(null)
  const [toast, setToast] = useState('')

  const reload = () => getAgents().then(setAgents).catch(() => {})
  useEffect(() => { reload(); getTools().then(setTools).catch(() => {}) }, [])

  function notify(msg: string) {
    setToast(msg)
    setTimeout(() => setToast(''), 2200)
  }

  return (
    <>
      <div className="page-head">
        <h1>智能体</h1><span className="sp" />
        <button className="btn primary" onClick={() => notify('新建：可复制自现有智能体（阶段1.5）')}>＋ 新建智能体</button>
      </div>
      <div className="card-grid">
        {agents.map((a, i) => (
          <div className="acard" key={a.name}>
            <div className="acard-head">
              <div className="icon-box">{ICONS[i % ICONS.length]}</div>
              <div className="acard-name">{a.name}<span className="sdot" title="运行中" /></div>
            </div>
            <div className="acard-desc">{a.description || '（无描述）'}</div>
            <div className="acard-foot">
              <button className="chatbtn" onClick={onChat}>💬 对话</button>
              <span style={{ fontSize: 12, color: 'var(--faint)' }}>{a.tools.length} 工具 · {a.runtime}</span>
              <button className="editbtn" onClick={() => setEditing(a.name)}>编辑</button>
            </div>
          </div>
        ))}
        <div className="acard newcard" onClick={() => notify('新建：可复制自现有智能体（阶段1.5）')}>
          ＋ 新建智能体
        </div>
      </div>

      {editing && (
        <AgentDrawer name={editing} tools={tools}
          onClose={() => setEditing(null)}
          onSaved={() => { setEditing(null); reload(); notify('已保存并应用 · 备份至 .versions/') }} />
      )}
      {toast && <div className={`toast ${toast ? 'show' : ''}`}>{toast}</div>}
    </>
  )
}
