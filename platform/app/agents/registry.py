"""注册表（Agent Hub 的核心）：加载注册包 → 校验 → 按运行时构建 → 缓存。

设计（docs/notes/03 第5节 + spec 4.x）：
- 注册包 = agents/*.yaml 文件（pen-agent 同思路：文件可读、git 可管、写盘即生效）；
- runtime 字段不绑定框架：RUNTIMES 表注册运行时适配器，统一暴露 astream_events；
- 更新即备份 .versions/<name>/，删除保留历史（配置变更有安全感）。
"""
import logging
import shutil
import time
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

import yaml

logger = logging.getLogger(__name__)


class RegistryError(Exception):
    """注册包不合法（加载/校验失败）。"""


class Registry:
    def __init__(self, agents_dir: Path | str, runtimes: dict[str, Callable] | None = None):
        self.agents_dir = Path(agents_dir)
        self.versions_dir = self.agents_dir / ".versions"
        # 运行时适配器表：spec["runtime"] → builder(spec) 返回带 astream_events 的对象
        # 阶段1 只有 langchain-v1；手搓/其他 SDK 在此注册即可（spec 异构接入原则）
        self.runtimes = runtimes or _default_runtimes()
        self._specs: dict[str, dict[str, Any]] = {}
        self._built: dict[str, Any] = {}
        self.reload()

    # ── 加载与校验 ─────────────────────────────
    def reload(self) -> None:
        self._specs.clear()
        self._built.clear()
        self.agents_dir.mkdir(parents=True, exist_ok=True)
        for f in sorted(self.agents_dir.glob("*.yaml")):
            spec = self._load_one(f)
            name = spec.get("name") or f.stem
            if name in self._specs:
                raise RegistryError(f"注册包重名: {name}（{f.name}）")
            self._validate(spec, f.name)
            self._specs[name] = spec
        logger.info("registry 已加载 %d 个 Agent: %s", len(self._specs), list(self._specs))

    def _load_one(self, f: Path) -> dict:
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            raise RegistryError(f"{f.name} 不是合法 YAML: {e}") from e
        if not isinstance(data, dict):
            raise RegistryError(f"{f.name} 内容必须是映射结构")
        return data

    def _validate(self, spec: dict, source: str) -> None:
        from app.tools.catalog import TOOL_CATALOG

        runtime = spec.get("runtime")
        if runtime not in self.runtimes:
            raise RegistryError(
                f"{source}: 未知 runtime '{runtime}'（可用: {sorted(self.runtimes)}）")
        allow = (spec.get("tools") or {}).get("allow") or []
        unknown = [t for t in allow if t not in TOOL_CATALOG]
        if unknown:
            raise RegistryError(f"{source}: 工具目录中不存在 {unknown}")
        if not (spec.get("system_prompt") or "").strip():
            raise RegistryError(f"{source}: system_prompt 不能为空")

    # ── 查询 ─────────────────────────────
    def list_names(self) -> list[str]:
        return list(self._specs)

    def list_versions(self, name: str) -> list[dict]:
        """版本历史：.versions/<name>/ 下的备份文件，按保存时间倒序。"""
        if name not in self._specs:
            raise RegistryError(f"Agent 不存在: {name}")
        vdir = self.versions_dir / name
        if not vdir.is_dir():
            return []
        out = []
        for f in vdir.glob("*.yaml"):
            out.append({"file": f.name, "saved_at": f.stat().st_mtime})
        return sorted(out, key=lambda v: v["saved_at"], reverse=True)

    def list_meta(self) -> list[dict]:
        return [
            {"name": s["name"], "description": s.get("description", ""),
             "runtime": s["runtime"], "tools": (s.get("tools") or {}).get("allow", [])}
            for s in self._specs.values()
        ]

    def get_spec(self, name: str) -> dict:
        if name not in self._specs:
            raise RegistryError(f"Agent 不存在: {name}")
        return self._specs[name]

    def get_agent(self, name: str):
        """构建（带缓存）运行时对象——chat API 的调用入口。"""
        if name not in self._built:
            spec = self.get_spec(name)
            builder = self.runtimes[spec["runtime"]]
            self._built[name] = builder(spec)
        return self._built[name]

    # ── 写操作（CRUD 落盘）─────────────────
    def create(self, spec: dict) -> dict:
        name = spec.get("name")
        if not name or not isinstance(name, str):
            raise RegistryError("name 必填")
        if name in self._specs:
            raise RegistryError(f"Agent 已存在: {name}")
        self._validate(spec, f"api:create:{name}")
        self._write(name, spec, backup=False)
        self._specs[name] = spec
        return self.list_meta_by(name)

    def update(self, name: str, spec: dict) -> dict:
        if name not in self._specs:
            raise RegistryError(f"Agent 不存在: {name}")
        if spec.get("name") != name:
            raise RegistryError("不允许改名（删除后新建）")
        self._validate(spec, f"api:update:{name}")
        self._write(name, spec, backup=True)
        self._specs[name] = spec
        self._built.pop(name, None)  # 失效缓存，下次按新配方构建
        return self.list_meta_by(name)

    def delete(self, name: str) -> None:
        if name not in self._specs:
            raise RegistryError(f"Agent 不存在: {name}")
        (self.agents_dir / f"{name}.yaml").unlink(missing_ok=True)
        self._specs.pop(name, None)
        self._built.pop(name, None)
        # .versions/<name>/ 保留——删除不抹历史

    def _write(self, name: str, spec: dict, *, backup: bool) -> None:
        target = self.agents_dir / f"{name}.yaml"
        if backup and target.exists():
            vdir = self.versions_dir / name
            vdir.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            uniq = uuid4().hex[:6]  # 秒内多次更新不互相覆盖（测试抓出的真实bug）
            shutil.copy2(target, vdir / f"{name}-{stamp}-{uniq}.yaml")
        target.write_text(
            yaml.safe_dump(spec, allow_unicode=True, sort_keys=False), encoding="utf-8")

    def list_meta_by(self, name: str) -> dict:
        return next(m for m in self.list_meta() if m["name"] == name)


def _default_runtimes() -> dict[str, Callable]:
    """平台内置运行时。新运行时（手搓 loop / 其他 SDK）在此登记。"""
    from app.agent.graph import build_langchain_agent
    return {"langchain-v1": build_langchain_agent}
