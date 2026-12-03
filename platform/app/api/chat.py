"""接口层：SSE 三事件协议（delta / tool / done）——对外契约，见 docs/notes/03 第3节。

铁律：本层不写业务，只做 解析 -> 调 agent -> 翻译事件流。
build_agent 在此经 registry 按 runtime 解析（测试通过 monkeypatch 该函数注入 FakeAgent）。
"""
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agents import get_registry
from app.obs.langfuse import get_callbacks

router = APIRouter()

DEFAULT_AGENT = "mall-user-assistant"


class ChatIn(BaseModel):
    message: str
    agent: str = DEFAULT_AGENT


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


async def _sse(message: str, agent_name: str):
    """SSE 翻译：LangGraph stream_mode="messages" → 三事件协议。

    为什么不用 astream_events(v2) 的 on_chat_model_stream（2026-12-03 排障实录）：
    当前 langchain create_agent 的模型节点内部走 ainvoke（非流式），token 级事件
    从不触发，导致"工具事件后直接 done、模型回答整体丢失"。
    messages 模式按消息粒度产出：ai 块（含 tool_calls 的调用轮/含文本的回答轮）+
    tool 块（工具结果）。阶段2 自定义流式模型节点后再升级为真 token 级 delta。
    """
    agent = build_agent(agent_name)
    config = {"callbacks": get_callbacks() or []}
    async for msg, _meta in agent.astream(
            {"messages": [("user", message)]}, config=config, stream_mode="messages"):
        kind = getattr(msg, "type", "")
        if kind != "ai":
            continue  # tool 结果块等不外发（工具事件已在调用轮发出）
        for tc in getattr(msg, "tool_calls", None) or []:
            payload = {"tool": tc.get("name"), "args": tc.get("args", {})}
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
        text = _extract_text(getattr(msg, "content", None))
        if text:
            yield f"data: {json.dumps({'delta': text}, ensure_ascii=False)}\n\n"
    yield 'data: {"done": true}\n\n'


@router.post("/api/chat")
async def chat(body: ChatIn):
    return StreamingResponse(_sse(body.message, body.agent), media_type="text/event-stream")
