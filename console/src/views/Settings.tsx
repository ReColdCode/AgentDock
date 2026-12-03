import { useEffect, useState } from 'react'
import { getStatus } from '../api'
import type { PlatformStatus } from '../api'

export default function Settings() {
  const [st, setSt] = useState<PlatformStatus | null>(null)
  useEffect(() => { getStatus().then(setSt).catch(() => {}) }, [])

  return (
    <>
      <div className="page-head"><h1>设置</h1></div>
      <div className="settings">
        <div className="vtabs">
          <button className="vtab on">模型与密钥</button>
          <button className="vtab">通用</button>
        </div>
        <div>
          <div className="pcard">
            <div className="prow">
              <h4>{st?.gateway_is_litellm ? 'LiteLLM 统一网关' : '直连供应商'}</h4>
              {st && <span className="status-ok">已连接</span>}
            </div>
            <div className="kv">接入方式：<code>{st?.llm_provider ?? '…'}</code></div>
            <div className="kv">默认模型：<code>{st?.llm_model ?? '…'}</code></div>
            <div className="kv">网关地址：<code>{st?.gateway ?? '…'}</code></div>
            <div className="kv">可观测：<code>{st?.langfuse_enabled ? 'Langfuse 已启用' : '未启用'}</code></div>
          </div>
          <div className="pcard planned">
            <div className="prow"><h4>密钥与配额管理</h4><span className="chip gray">阶段 1.5</span></div>
            <div className="kv">virtual key 发放、按 Agent 配额与预算、成本报表——数据已由 LiteLLM 记录，管理界面随控制台完善。</div>
          </div>
          <div className="pcard planned">
            <div className="prow"><h4>已注册智能体</h4></div>
            <div className="kv">{st?.agents.map(a => <code key={a} style={{ marginRight: 8 }}>{a}</code>) ?? '…'}</div>
          </div>
        </div>
      </div>
    </>
  )
}
