"""接口层：SSE 四事件协议（session / delta / tool / done）——对外契约，见 docs/notes/03。

铁律：本层不写业务，只做 解析 -> 调 agent -> 翻译事件流 + 会话读写编排。
build_agent 在此经 registry 按 runtime 解析（测试通过 monkeypatch 该函数注入 FakeAgent）。

P1 设计决策（2026-12-03 用户拍板，docs/notes/09）：
- 会话唯一真相源 = 平台库 agentdock（无 checkpointer/Redis）；
- 落库时机：用户消息请求即写；助手文本+工具明细在流结束（finally）单事务写——
  客户端中断（GeneratorExit）也落半截回答（半截优于丢失）；
- 同会话并发 = 进程内按 session 串行（asyncio.Lock；多实例部署升级 Redis 锁=P6 话题）；
- 会话绑定 agent：跨 agent 传旧 session → 422（状态冲突）；未知 session → 404。
"""
import asyncio
import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app import sessions as store
from app.agents import get_registry
from app.models import MessageRow
from app.obs.langfuse import get_callbacks

router = APIRouter()

DEFAULT_AGENT = "mall-user-assistant"

# 会话级串行锁（决策②）：单进程足够；锁对象生命周期随 dict 常驻，量级为字节级，不清理
_session_locks: dict[str, asyncio.Lock] = {}


def _lock_for(sid: str) -> asyncio.Lock:
    return _session_locks.setdefault(sid, asyncio.Lock())


class ChatIn(BaseModel):
    message: str
    agent: str = DEFAULT_AGENT
    session_id: str | None = None


def build_agent(name: str = DEFAULT_AGENT):
    """按注册包解析运行时对象（registry 内带构建缓存）。"""
    return get_registry().get_agent(name)


def _extract_text(content) -> str:
    """兼容两种流式 content 形态：纯字符串（OpenAI 系）与内容块列表（Anthropic 系）。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    return ""


@router.post("/api/chat")
async def chat(body: ChatIn):
    # 会话解析：新建 / 校验存在与 agent 归属（资源语义：404=不存在，422=状态冲突）
    if body.session_id is None:
        row = await store.create_session(body.agent, body.message)
    else:
        row = await store.get_session(body.session_id)
        if row is None:
            raise HTTPException(404, f"会话不存在: {body.session_id}")
        if row.agent != body.agent:
            raise HTTPException(422, "会话属于其它智能体，请换会话或改 agent 参数")
    return StreamingResponse(_sse(body.message, row.agent, row.id),
                             media_type="text/event-stream")


async def _sse(message: str, agent_name: str, sid: str):
    """SSE 翻译：LangGraph stream_mode="messages" → 四事件协议。

    为什么不用 astream_events(v2) 的 on_chat_model_stream（2026-12-03 排障实录）：
    当前 langchain create_agent 的模型节点内部走 ainvoke（非流式），token 级事件
    从不触发，导致"工具事件后直接 done、模型回答整体丢失"。
    messages 模式按消息粒度产出：ai 块（含 tool_calls 的调用轮/含文本的回答轮）+
    tool 块（工具结果）。阶段2 自定义流式模型节点后再升级为真 token 级 delta。
    """
    async with _lock_for(sid):
        # 用户消息请求即写：客户端秒断也有"用户问了什么"的记录
        await store.append_messages(sid, [MessageRow(
            session_id=sid, role="user", content=message)])
        history = await store.load_history(sid)
        agent = build_agent(agent_name)
        config = {"callbacks": get_callbacks() or []}
        text_acc: list[str] = []
        tool_rows: list[MessageRow] = []
        try:
            yield f'data: {json.dumps({"session": sid, "agent": agent_name}, ensure_ascii=False)}\n\n'
            async for msg, _meta in agent.astream(
                    {"messages": history + [("user", message)]},
                    config=config, stream_mode="messages"):
                kind = getattr(msg, "type", "")
                if kind != "ai":
                    continue  # tool 结果块不外发（工具事件已在调用轮发出）
                for tc in getattr(msg, "tool_calls", None) or []:
                    tool_rows.append(MessageRow(
                        session_id=sid, role="tool", content="",
                        tool_name=tc.get("name"), tool_args=tc.get("args", {})))
                    payload = {"tool": tc.get("name"), "args": tc.get("args", {})}
                    yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                text = _extract_text(getattr(msg, "content", None))
                if text:
                    text_acc.append(text)
                    yield f"data: {json.dumps({'delta': text}, ensure_ascii=False)}\n\n"
            yield 'data: {"done": true}\n\n'
        finally:
            # 中断（GeneratorExit/硬取消）也落库：半截回答优于丢回答。
            # shield+ensure_future：客户端断开时 starlette 取消整个任务，
            # 裸 await 会跟着被取消杀死——先挂任务到循环再等，数据任务跑得完。
            text = "".join(text_acc)
            rows = tool_rows + ([MessageRow(session_id=sid, role="assistant",
                                            content=text)] if text else [])
            try:
                await asyncio.shield(asyncio.ensure_future(
                    store.append_messages(sid, rows)))
            except Exception:
                pass  # 落库失败不掩盖原异常；真实平台此处应告警（P5 可观测挂点）
