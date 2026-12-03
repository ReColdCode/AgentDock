import { useEffect, useState } from 'react'
import { getAgent, updateAgent, getVersions } from '../api'
import type { AgentSpec, ToolMeta, VersionMeta } from '../api'

type Tab = 'prompt' | 'matrix' | 'ver'

/** 抽屉编辑器（pen-agent 同款交互）：提示词与配置 / 工具矩阵 / 版本历史。 */
export default function AgentDrawer({ name, tools, onClose, onSaved }: {
  name: string; tools: ToolMeta[]; onClose: () => void; onSaved: () => void
}) {
  const [tab, setTab] = useState<Tab>('prompt')
  const [spec, setSpec] = useState<AgentSpec | null>(null)
  const [versions, setVersions] = useState<VersionMeta[]>([])
  const [dirty, setDirty] = useState(false)
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState('')

  useEffect(() => {
    getAgent(name).then(s => setSpec(s)).catch(e => setErr(String(e)))
    getVersions(name).then(setVersions).catch(() => {})
  }, [name])

  if (!spec) return (
    <>
      <div className="mask show" onClick={onClose} />
      <div className="drawer show"><div className="drawer-body">
        {err ? <div className="empty"><b>加载失败</b>{err}</div> : '加载中…'}
      </div></div>
    </>
  )

  const toggleTool = (t: string) => {
    const allow = new Set(spec.tools.allow)
    if (allow.has(t)) allow.delete(t); else allow.add(t)
    setSpec({ ...spec, tools: { allow: [...allow] } })
    setDirty(true)
  }

  async function save() {
    const snapshot = spec
    if (!snapshot) return
    setSaving(true); setErr('')
    try {
      await updateAgent(name, snapshot)
      onSaved()
    } catch (e) {
      setErr(String(e))
    } finally { setSaving(false) }
  }

  return (
    <>
      <div className="mask show" onClick={onClose} />
      <div className="drawer show">
        <div className="drawer-head">
          <div className="row">
            <div className="icon-box">🤖</div>
            <div style={{ minWidth: 0 }}>
              <h3>{spec.name}</h3>
              <div className="sub">{spec.runtime} · {spec.model.name} · {dirty ? '未保存' : '已发布'}</div>
            </div>
            <span style={{ marginLeft: 'auto' }} />
            <button className="btn" onClick={onClose} style={{ padding: '4px 12px' }}>✕</button>
          </div>
          <div className="dtabs">
            {([['prompt', '提示词与配置'], ['matrix', '工具矩阵'], ['ver', '版本历史']] as [Tab, string][]).map(([k, l]) => (
              <button key={k} className={`dtab ${tab === k ? 'on' : ''}`} onClick={() => setTab(k)}>{l}</button>
            ))}
          </div>
        </div>

        <div className="drawer-body">
          {tab === 'prompt' && (
            <>
              <div className="grid2">
                <div className="field"><label>模型</label>
                  <input value={spec.model.name} onChange={e => { setSpec({ ...spec, model: { ...spec.model, name: e.target.value } }); setDirty(true) }} />
                </div>
                <div className="field"><label>温度</label>
                  <input type="number" step="0.1" min="0" max="2" value={spec.model.temperature}
                    onChange={e => { setSpec({ ...spec, model: { ...spec.model, temperature: Number(e.target.value) } }); setDirty(true) }} />
                </div>
              </div>
              <div className="field"><label>描述</label>
                <input value={spec.description} onChange={e => { setSpec({ ...spec, description: e.target.value }); setDirty(true) }} />
              </div>
              <div className="field"><label>系统提示词</label>
                <textarea value={spec.system_prompt}
                  onChange={e => { setSpec({ ...spec, system_prompt: e.target.value }); setDirty(true) }} />
              </div>
            </>
          )}

          {tab === 'matrix' && (
            <>
              <p style={{ fontSize: 12.5, color: 'var(--muted)', marginBottom: 10 }}>
                每个工具显式声明开关（fail-closed）。点按切换，保存后生效。
              </p>
              <div className="mwrap">
                <table className="mtx">
                  <thead><tr><th>工具</th><th>域</th><th>风险</th><th>启用</th></tr></thead>
                  <tbody>
                    {tools.map(t => {
                      const on = spec.tools.allow.includes(t.name)
                      return (
                        <tr key={t.name}>
                          <td className="tn">{t.name}</td>
                          <td>{t.domain}</td>
                          <td><span className={`chip ${t.risk}`}>{t.risk === 'wr' ? '写' : '读'}</span></td>
                          <td><button className={`tgl ${on ? 'on' : ''}`} onClick={() => toggleTool(t.name)}>
                            {on ? '开' : '关'}
                          </button></td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {tab === 'ver' && (
            versions.length === 0 ? <div className="empty"><b>暂无历史版本</b>第一次保存更新后会出现</div> :
            versions.map(v => (
              <div className="ver" key={v.file}>
                <span className="v">v</span>
                <div><b className="mono" style={{ fontSize: 12.5 }}>{v.file}</b>
                  <small>{new Date(v.saved_at * 1000).toLocaleString('zh-CN')}</small></div>
              </div>
            ))
          )}
          {err && <div style={{ color: '#DC2626', fontSize: 12.5, marginTop: 8 }}>{err}</div>}
        </div>

        <div className="drawer-foot">
          <span className="hint">{dirty ? '有未保存的修改——保存将自动备份当前版本' : '没有未保存的修改'}</span>
          <span className="sp" />
          <button className="btn" onClick={onClose}>取消</button>
          <button className="btn primary" onClick={save} disabled={!dirty || saving}>
            {saving ? '保存中…' : '保存并应用'}
          </button>
        </div>
      </div>
    </>
  )
}
