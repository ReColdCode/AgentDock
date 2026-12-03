"""T4.2 后端补齐：/api/tools、/api/agents/{name}/versions、/api/platform/status。"""
from fastapi.testclient import TestClient

SPEC = {
    "name": "tmp-agent",
    "description": "临时",
    "runtime": "langchain-v1",
    "model": {"name": "glm-4.7", "temperature": 0.2},
    "tools": {"allow": ["item.search"]},
    "system_prompt": "你是临时助手。",
}


def _setup(tmp_path, monkeypatch):
    from app.main import app
    from app.api import agents as agents_api
    from app.agents.registry import Registry

    reg = Registry(agents_dir=tmp_path)
    monkeypatch.setattr(agents_api, "get_registry", lambda: reg)
    return TestClient(app), reg


def test_tools_listing(tmp_path, monkeypatch):
    client, _ = _setup(tmp_path, monkeypatch)
    r = client.get("/api/tools")
    assert r.status_code == 200
    tools = {t["name"]: t for t in r.json()}
    assert "item.search" in tools
    assert tools["item.search"]["risk"] == "ro"
    assert tools["item.search"]["domain"] == "商品域"


def test_versions_listing(tmp_path, monkeypatch):
    client, _ = _setup(tmp_path, monkeypatch)
    client.post("/api/agents", json=SPEC)
    # 无更新 → 空列表
    assert client.get("/api/agents/tmp-agent/versions").json() == []
    # 两次更新 → 两个版本，按时间倒序
    client.put("/api/agents/tmp-agent", json={**SPEC, "system_prompt": "v2"})
    client.put("/api/agents/tmp-agent", json={**SPEC, "system_prompt": "v3"})
    vers = client.get("/api/agents/tmp-agent/versions").json()
    assert len(vers) == 2
    assert all("file" in v and "saved_at" in v for v in vers)
    # 不存在的 agent → 422
    assert client.get("/api/agents/nope/versions").status_code == 422


def test_platform_status_no_secrets(tmp_path, monkeypatch):
    client, _ = _setup(tmp_path, monkeypatch)
    r = client.get("/api/platform/status")
    assert r.status_code == 200
    body = r.json()
    for key in ("llm_provider", "llm_model", "gateway", "langfuse_enabled", "agents"):
        assert key in body, f"缺少字段 {key}"
    # 铁律：任何密钥不得出现在响应里
    import json
    raw = json.dumps(body)
    assert "sk-" not in raw and "cb224fc8" not in raw, "响应泄漏密钥"
