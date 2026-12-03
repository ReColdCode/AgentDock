"""商城网关客户端（AuthClient）：JWT 的获取/缓存/续期，业务工具的共享底座。

设计决策（Task5 方案A，2026-12-03）：
- Agent 作为"真实客户端"过完整鉴权链：登录换 JWT → 带 authorization 头走网关。
  备选"直连服务 + 伪造 user-Info 头"被否——绕过鉴权层是安全反模式，且阶段2
  的网关侧限流对不过网关的流量无能为力。
- 适配器模式：把"谁在调用"（登录、token 生命周期、401 竞态兜底）封装在此，
  工具层只管业务语义，对鉴权无感。
- fail-closed：密码未配置直接抛错，绝不静默降级。
"""
import base64
import json
import time
from typing import Any

import httpx

from app.config import settings

_EXPIRY_MARGIN = 60.0  # 提前 60s 视为过期：宁可多登一次，不赌边界


class MallAuthError(RuntimeError):
    """登录失败或 JWT 不可用——fail-fast，让调用方（Agent/评测）明确感知。"""


def _jwt_exp(token: str) -> float:
    """从 JWT payload 解出 exp（标准三段 header.payload.signature）。

    解析失败按 30 分钟 TTL 兜底（网关 tokenTTL: 30m）——客户端不该因
    token 内部格式变化而崩，最坏结果是多登一次。
    """
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)  # base64url 补齐 padding
        data = json.loads(base64.urlsafe_b64decode(payload))
        return float(data.get("exp") or 0)
    except Exception:
        return time.time() + 1800


class MallClient:
    """带 token 生命周期的网关请求器。工具通过模块级单例 mall_client 使用。

    并发说明：多个工具同时临期会各自登录一次（良性竞态，多一次登录请求），
    阶段2 压测时再加 asyncio.Lock 收敛。
    """

    def __init__(self) -> None:
        self._token: str | None = None
        self._exp: float = 0.0

    async def _login(self) -> None:
        if not settings.mall_agent_password:
            raise MallAuthError("mall_agent_password 未配置（.env），工具已 fail-closed")
        async with httpx.AsyncClient(timeout=5.0) as c:
            resp = await c.post(
                f"{settings.mall_gateway_url}/users/login",
                json={"username": settings.mall_agent_username,
                      "password": settings.mall_agent_password},
            )
        if resp.status_code != 200 or not (resp.json() or {}).get("token"):
            raise MallAuthError(f"网关登录失败: HTTP {resp.status_code}")
        self._token = resp.json()["token"]
        self._exp = _jwt_exp(self._token)

    async def _ensure_token(self) -> str:
        if not self._token or time.time() >= self._exp - _EXPIRY_MARGIN:
            await self._login()
        return self._token

    async def request(self, method: str, path: str, *,
                      json_body: Any = None, _retried: bool = False) -> httpx.Response:
        """发业务请求。401 时失效缓存并重登重试恰好一次（吊销/登出竞态兜底）。"""
        token = await self._ensure_token()
        async with httpx.AsyncClient(timeout=5.0) as c:
            resp = await c.request(method, f"{settings.mall_gateway_url}{path}",
                                   headers={"authorization": token}, json=json_body)
        if resp.status_code == 401 and not _retried:
            self._token = None
            return await self.request(method, path, json_body=json_body, _retried=True)
        return resp


mall_client = MallClient()  # 模块级单例：token 缓存跨请求复用
