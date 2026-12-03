/** 平台 API 客户端：REST + SSE（唯一后端出口）。 */

export interface AgentMeta {
  name: string
  description: string
  runtime: string
  tools: string[]
}

export interface AgentSpec {
  name: string
  description: string
  runtime: string
  model: { name: string; temperature: number }
  tools: { allow: string[] }
  system_prompt: string
}

export interface ToolMeta { name: string; risk: 'ro' | 'wr'; domain: string }
export interface VersionMeta { file: string; saved_at: number }
export interface PlatformStatus {
  llm_provider: string
  llm_model: string
  gateway: string
  gateway_is_litellm: boolean
  langfuse_enabled: boolean
  agents: string[]
}

async function j<T>(resp: Response): Promise<T> {
  if (!resp.ok) throw new Error((await resp.json().catch(() => ({}))).detail ?? `HTTP ${resp.status}`)
  return resp.json()
}

export const getAgents = () => fetch('/api/agents').then(r => j<AgentMeta[]>(r))
export const getAgent = (name: string) => fetch(`/api/agents/${name}`).then(r => j<AgentSpec>(r))
export const createAgent = (spec: AgentSpec) =>
  fetch('/api/agents', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(spec) }).then(r => j<AgentMeta>(r))
export const updateAgent = (name: string, spec: AgentSpec) =>
  fetch(`/api/agents/${name}`, { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify(spec) }).then(r => j<AgentMeta>(r))
export const deleteAgent = (name: string) =>
  fetch(`/api/agents/${name}`, { method: 'DELETE' }).then(r => j<{ ok: boolean }>(r))
export const getVersions = (name: string) =>
  fetch(`/api/agents/${name}/versions`).then(r => j<VersionMeta[]>(r))
export const getTools = () => fetch('/api/tools').then(r => j<ToolMeta[]>(r))
export const getStatus = () => fetch('/api/platform/status').then(r => j<PlatformStatus>(r))

export interface SessionMeta { id: string; agent: string; title: string; created_at: string | null; updated_at: string | null }
export interface SessionMessage { role: 'user' | 'assistant' | 'tool'; content: string; tool_name?: string | null; tool_args?: Record<string, unknown> | null; created_at: string | null }
export interface SessionDetail extends SessionMeta { messages: SessionMessage[] }

export const getSessions = (agent?: string) =>
  fetch(`/api/sessions${agent ? `?agent=${encodeURIComponent(agent)}` : ''}`).then(r => j<{ items: SessionMeta[]; total: number }>(r))
export const getSession = (id: string) => fetch(`/api/sessions/${id}`).then(r => j<SessionDetail>(r))
export const renameSession = (id: string, title: string) =>
  fetch(`/api/sessions/${id}`, { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ title }) })
export const deleteSession = (id: string) => fetch(`/api/sessions/${id}`, { method: 'DELETE' })

/** SSE 对话：yield {session | delta | tool | done}。首事件 session 携带服务端会话 id。 */
export async function* chatSSE(agent: string, message: string, sessionId?: string): AsyncGenerator<{ session?: string; agent?: string; delta?: string; tool?: string; args?: Record<string, unknown>; done?: boolean }> {
  const resp = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ agent, message, session_id: sessionId ?? null }),
  })
  if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`)
  const reader = resp.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buf += dec.decode(value, { stream: true })
    const parts = buf.split('\n\n')
    buf = parts.pop() ?? ''
    for (const p of parts) {
      if (!p.startsWith('data:')) continue
      try { yield JSON.parse(p.slice(5).trim()) } catch { /* 跳过坏帧 */ }
    }
  }
}
