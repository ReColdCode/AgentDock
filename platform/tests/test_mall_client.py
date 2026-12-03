"""MallClient 单测：JWT 获取/缓存/续期/401重试。respx 打桩，不碰真实网关。"""
import base64
import json
import time

import pytest
import respx
from httpx import Response

from app.config import settings


def _make_token(exp_offset: int = 1800) -> str:
    """构造真实结构的 JWT（header.payload.signature），payload 含 exp。"""
    payload = base64.urlsafe_b64encode(
        json.dumps({"userId": 1, "exp": int(time.time()) + exp_offset}).encode()
    ).decode().rstrip("=")
    return f"h.{payload}.s"


def _client() -> "MallClient":
    from app.tools.mall_client import MallClient
    return MallClient()


@respx.mock
@pytest.mark.asyncio
async def test_login_then_token_reused(monkeypatch):
    """登录一次后 token 应被缓存复用，后续请求不再登录。"""
    monkeypatch.setattr(settings, "mall_agent_password", "agent123")
    login = respx.post(f"{settings.mall_gateway_url}/users/login").respond(
        200, json={"token": _make_token()})
    respx.get(f"{settings.mall_gateway_url}/carts").respond(200, json=[])

    c = _client()
    await c.request("GET", "/carts")
    await c.request("GET", "/carts")

    assert login.call_count == 1, "第二次请求应复用缓存 token，不再登录"


@respx.mock
@pytest.mark.asyncio
async def test_request_carries_authorization_header(monkeypatch):
    """业务请求必须带 authorization 头（Agent 过网关鉴权的核心断言）。"""
    monkeypatch.setattr(settings, "mall_agent_password", "agent123")
    respx.post(f"{settings.mall_gateway_url}/users/login").respond(200, json={"token": _make_token()})
    route = respx.get(f"{settings.mall_gateway_url}/carts").respond(200, json=[])

    await _client().request("GET", "/carts")

    auth = route.calls.last.request.headers.get("authorization")
    assert auth and auth.startswith("h."), "应携带登录获取的 JWT"


@respx.mock
@pytest.mark.asyncio
async def test_near_expiry_token_relogins(monkeypatch):
    """token 距过期不足 60s（提前量）应主动重登，不等 401。"""
    monkeypatch.setattr(settings, "mall_agent_password", "agent123")
    login = respx.post(f"{settings.mall_gateway_url}/users/login").respond(
        200, json={"token": _make_token(exp_offset=30)})  # 30s 后过期 < 60s 提前量
    respx.get(f"{settings.mall_gateway_url}/carts").respond(200, json=[])

    c = _client()
    await c.request("GET", "/carts")   # 登录
    await c.request("GET", "/carts")   # token 临期 → 应再登一次

    assert login.call_count == 2, "临期 token 应主动刷新"


@respx.mock
@pytest.mark.asyncio
async def test_401_triggers_relogin_and_retry(monkeypatch):
    """401（token 被吊销等竞态）应失效缓存、重登、重试一次且成功。"""
    monkeypatch.setattr(settings, "mall_agent_password", "agent123")
    login = respx.post(f"{settings.mall_gateway_url}/users/login").respond(
        200, json={"token": _make_token()})
    carts = respx.get(f"{settings.mall_gateway_url}/carts")
    carts.side_effect = [Response(401), Response(200, json=[{"id": 1}])]

    resp = await _client().request("GET", "/carts")

    assert resp.status_code == 200
    assert login.call_count == 2, "401 后应重登一次"
    assert len(carts.calls) == 2, "业务请求应重试恰好一次"


@pytest.mark.asyncio
async def test_missing_password_fails_closed(monkeypatch):
    """密码未配置必须 fail-fast，不发任何 HTTP 请求。"""
    monkeypatch.setattr(settings, "mall_agent_password", "")
    respx.post(f"{settings.mall_gateway_url}/users/login").respond(200, json={"token": "x"})

    from app.tools.mall_client import MallAuthError
    with pytest.raises(MallAuthError):
        await _client().request("GET", "/carts")


@respx.mock
@pytest.mark.asyncio
async def test_login_rejected_raises(monkeypatch):
    """登录被拒（密码错 4xx/5xx）应抛 MallAuthError 而非静默降级。"""
    monkeypatch.setattr(settings, "mall_agent_password", "wrong")
    respx.post(f"{settings.mall_gateway_url}/users/login").respond(400, json={"message": "用户名错误"})

    from app.tools.mall_client import MallAuthError
    with pytest.raises(MallAuthError):
        await _client().request("GET", "/carts")
