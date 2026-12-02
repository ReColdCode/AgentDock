"""组装根：把各层接进 FastAPI。"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.chat import router as chat_router

_STATIC = Path(__file__).parent.parent / "static"

app = FastAPI(title="AgentDock Platform (stage0)")
app.include_router(chat_router)
app.mount("/static", StaticFiles(directory=_STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(_STATIC / "index.html")
