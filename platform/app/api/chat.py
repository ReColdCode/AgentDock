"""接口层：SSE 三事件协议（delta / tool / done）——对外契约，见 docs/notes/03 第3节。

铁律：本层不写业务，只做 解析 -> 调 agent -> 翻译事件流。
"""
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agent.graph import build_agent
from app.obs.langfuse import get_callbacks

router = APIRouter()


class ChatIn(BaseModel):
    message: str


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


async def _sse(message: str):
    agent = build_agent()
    config = {"callbacks": get_callbacks() or []}
    async for ev in agent.astream_events(
            {"messages": [("user", message)]}, config=config, version="v2"):
        if ev["event"] == "on_chat_model_stream":
            text = _extract_text(getattr(ev["data"].get("chunk"), "content", None))
            if text:
                yield f"data: {json.dumps({'delta': text}, ensure_ascii=False)}\n\n"
        elif ev["event"] == "on_tool_start":
            payload = {"tool": ev["name"], "args": ev["data"].get("input")}
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
    yield 'data: {"done": true}\n\n'


@router.post("/api/chat")
async def chat(body: ChatIn):
    return StreamingResponse(_sse(body.message), media_type="text/event-stream")
