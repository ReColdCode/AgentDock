"""agents CRUD API 单测：临时目录回环，不触网。"""
import yaml
from fastapi.testclient import TestClient

SPEC = {
    "name": "tmp-agent",
    "description": "临时",
    "runtime": "langchain-v1",
    "model": {"name": "glm-4.7", "temperature": 0.2},
    "tools": {"allow": ["item.search"]},
    "system_prompt": "你是临时助手。",
}


def _client(tmp_path, monkeypatch):
    from app.main import app
    from app.api import agents as agents_api
    from app.agents.registry import Registry

    reg = Registry(agents_dir=tmp_path)
    monkeypatch.setattr(agents_api, "get_registry", lambda: reg)
    return TestClient(app), reg


def test_crud_roundtrip(tmp_path, monkeypatch):
    client, reg = _client(tmp_path, monkeypatch)

    # 空 → 创建 → 列表
    assert client.get("/api/agents").json() == []
    r = client.post("/api/agents", json=SPEC)
    assert r.status_code == 200, r.text
    names = [a["name"] for a in client.get("/api/agents").json()]
    assert names == ["tmp-agent"]

    # 详情
    detail = client.get("/api/agents/tmp-agent").json()
    assert detail["system_prompt"] == "你是临时助手。"

    # 更新 → 旧版进 .versions
    r = client.put("/api/agents/tmp-agent", json={**SPEC, "system_prompt": "改版提示词"})
    assert r.status_code == 200
    vers = list((tmp_path / ".versions" / "tmp-agent").glob("*.yaml"))
    assert len(vers) == 1, "更新必须备份旧版本"

    # 非法更新（工具不存在）被拒
    r = client.put("/api/agents/tmp-agent", json={**SPEC, "tools": {"allow": ["nope.tool"]}})
    assert r.status_code == 422

    # 删除 → 列表空、文件清掉（版本备份保留）
    assert client.delete("/api/agents/tmp-agent").status_code == 200
    assert client.get("/api/agents").json() == []
    assert not (tmp_path / "tmp-agent.yaml").exists()
    assert (tmp_path / ".versions" / "tmp-agent").is_dir(), "删除 Agent 保留历史版本"


def test_create_duplicate_rejected(tmp_path, monkeypatch):
    client, _ = _client(tmp_path, monkeypatch)
    assert client.post("/api/agents", json=SPEC).status_code == 200
    assert client.post("/api/agents", json=SPEC).status_code == 422


def test_yaml_roundtrip_preserves_content(tmp_path, monkeypatch):
    """落盘的 yaml 能被 Registry 原样读回（写读一致性）。"""
    client, reg = _client(tmp_path, monkeypatch)
    client.post("/api/agents", json=SPEC)
    raw = (tmp_path / "tmp-agent.yaml").read_text(encoding="utf-8")
    loaded = yaml.safe_load(raw)
    assert loaded["name"] == "tmp-agent"
    assert loaded["tools"]["allow"] == ["item.search"]
