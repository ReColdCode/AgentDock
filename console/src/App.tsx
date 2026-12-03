import { useState } from 'react'
import Playground from './views/Playground'
import Agents from './views/Agents'
import Catalog from './views/Catalog'
import Settings from './views/Settings'
import Evals from './views/Evals'

type View = 'chat' | 'agents' | 'catalog' | 'evals' | 'settings'

const NAV: { group: string; items: { key: View; icon: string; label: string; stg?: string }[] }[] = [
  { group: '工作台', items: [{ key: 'chat', icon: '💬', label: '对话' }] },
  { group: '管理', items: [
    { key: 'agents', icon: '🤖', label: '智能体' },
    { key: 'catalog', icon: '🧰', label: '工具目录' },
    { key: 'evals', icon: '📊', label: '评测', stg: '阶段 3' },
    { key: 'settings', icon: '⚙️', label: '设置' },
  ] },
]

export default function App() {
  const [view, setView] = useState<View>('chat')
  return (
    <>
      <aside className="sidebar">
        <div className="brand">
          <div className="logo">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M4 15a8 8 0 0 1 16 0" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" />
              <path d="M12 3v4M5 19h14" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" />
            </svg>
          </div>
          <div><b>AgentDock</b><small>智能体中台</small></div>
        </div>
        {NAV.map(g => (
          <div key={g.group}>
            <div className="navgroup">{g.group}</div>
            {g.items.map(it => (
              <button key={it.key} className={`snav-item ${view === it.key ? 'on' : ''}`}
                onClick={() => setView(it.key)}>
                <span className="ico">{it.icon}</span>{it.label}
                {it.stg && <span className="stg">{it.stg}</span>}
              </button>
            ))}
          </div>
        ))}
        <div className="sidefoot"><div className="live"><span className="dot" />实时已连接</div></div>
      </aside>
      <div className="main"><div className="content">
        {view === 'chat' && <Playground />}
        {view === 'agents' && <Agents onChat={() => setView('chat')} />}
        {view === 'catalog' && <Catalog />}
        {view === 'evals' && <Evals />}
        {view === 'settings' && <Settings />}
      </div></div>
    </>
  )
}
