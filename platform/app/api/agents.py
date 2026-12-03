"""Agent 注册包 CRUD API（控制台的后端依赖）。

文件即真相：PUT 保存即写 agents/*.yaml 并备份 .versions/（写盘即生效）。
"""
from typing import Any

from fastapi import APIRouter, HTTPException

from app.agents import get_registry
from app.agents.registry import RegistryError

router = APIRouter()


def _err(e: RegistryError) -> HTTPException:
    return HTTPException(status_code=422, detail=str(e))


@router.get("/api/agents")
def list_agents() -> list[dict]:
    return get_registry().list_meta()


@router.get("/api/agents/{name}")
def get_agent_detail(name: str) -> dict[str, Any]:
    try:
        return get_registry().get_spec(name)
    except RegistryError as e:
        raise _err(e)


@router.get("/api/agents/{name}/versions")
def list_agent_versions(name: str) -> list[dict]:
    try:
        return get_registry().list_versions(name)
    except RegistryError as e:
        raise _err(e)


@router.post("/api/agents")
def create_agent_spec(spec: dict[str, Any]) -> dict:
    try:
        return get_registry().create(spec)
    except RegistryError as e:
        raise _err(e)


@router.put("/api/agents/{name}")
def update_agent_spec(name: str, spec: dict[str, Any]) -> dict:
    try:
        return get_registry().update(name, spec)
    except RegistryError as e:
        raise _err(e)


@router.delete("/api/agents/{name}")
def delete_agent_spec(name: str) -> dict:
    try:
        get_registry().delete(name)
        return {"ok": True}
    except RegistryError as e:
        raise _err(e)
