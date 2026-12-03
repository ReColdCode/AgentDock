"""registry 单测：spec 加载与四条校验规则（不触网、不建模型）。"""
import pytest

from app.agents.registry import Registry, RegistryError

VALID = """\
name: test-agent
description: 测试
runtime: langchain-v1
model:
  name: glm-4.7
  temperature: 0.2
tools:
  allow: [item.search]
system_prompt: |
  你是测试助手。
"""


def _write(tmp_path, filename, content):
    (tmp_path / filename).write_text(content, encoding="utf-8")


def test_load_valid_spec(tmp_path):
    _write(tmp_path, "test-agent.yaml", VALID)
    reg = Registry(agents_dir=tmp_path)
    spec = reg.get_spec("test-agent")
    assert spec["runtime"] == "langchain-v1"
    assert spec["tools"]["allow"] == ["item.search"]
    assert reg.list_names() == ["test-agent"]


def test_unknown_tool_rejected(tmp_path):
    _write(tmp_path, "bad.yaml", VALID.replace("[item.search]", "[nope.tool]"))
    with pytest.raises(RegistryError, match="nope.tool"):
        Registry(agents_dir=tmp_path)


def test_unknown_runtime_rejected(tmp_path):
    _write(tmp_path, "bad.yaml", VALID.replace("langchain-v1", "some-future-sdk"))
    with pytest.raises(RegistryError, match="runtime"):
        Registry(agents_dir=tmp_path)


def test_duplicate_name_rejected(tmp_path):
    _write(tmp_path, "a.yaml", VALID)
    _write(tmp_path, "b.yaml", VALID)
    with pytest.raises(RegistryError, match="重名"):
        Registry(agents_dir=tmp_path)


def test_malformed_yaml_rejected(tmp_path):
    _write(tmp_path, "bad.yaml", "name: [unclosed")
    with pytest.raises(RegistryError):
        Registry(agents_dir=tmp_path)
