"""组装根：把各层接进 FastAPI。"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agents import get_registry  # noqa: F401  启动即加载校验注册包
from app.api.agents import router as agents_router
from app.api.chat import router as chat_router
from app.api.meta import router as meta_router

_STATIC = Path(__file__).parent.parent / "static"

app = FastAPI(title="AgentDock Platform")
app.include_router(chat_router)
app.include_router(agents_router)
app.include_router(meta_router)
get_registry()  # import 时即校验全部注册包，坏包启动即炸（fail-fast）
app.mount("/static", StaticFiles(directory=_STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(_STATIC / "index.html")
