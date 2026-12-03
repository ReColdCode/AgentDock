import { useEffect, useState } from 'react'
import { getTools } from '../api'
import type { ToolMeta } from '../api'

export default function Catalog() {
  const [tools, setTools] = useState<ToolMeta[]>([])
  useEffect(() => { getTools().then(setTools).catch(() => {}) }, [])

  const byDomain = tools.reduce<Record<string, ToolMeta[]>>((acc, t) => {
    ;(acc[t.domain] ??= []).push(t)
    return acc
  }, {})

  return (
    <>
      <div className="page-head">
        <h1>工具目录</h1><span className="sp" />
        <button className="btn primary">＋ 注册新工具</button>
      </div>
      <div className="domains">
        {Object.entries(byDomain).map(([domain, ts]) => (
          <div className="domain" key={domain}>
            <h4>{domain}</h4>
            {ts.map(t => (
              <div className="toolrow" key={t.name}>
                <code>{t.name}</code>
                <span className="chip gray" style={{ marginLeft: 'auto' }}>{t.risk === 'wr' ? '写' : '读'}</span>
              </div>
            ))}
          </div>
        ))}
        {tools.length === 0 && <div className="empty"><b>目录为空</b>等待平台注册工具</div>}
      </div>
    </>
  )
}
