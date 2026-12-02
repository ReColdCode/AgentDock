"""商品域工具（适配器模式）：把商城 REST API 翻译成 Agent 可调用的工具。

约定（见 docs/notes/03 第5节）：
- 工具名用"域.动作"格式（item.search）——多 Agent 共存时的命名空间；
- 输出只保留 LLM 需要的字段，控制上下文 token；
- 阶段1演进：本文件保持不变，catalog.py 登记本域工具后由 registry 按注册包勾选。
"""
import json

import httpx
from langchain.tools import tool

from app.config import settings


@tool("item.search")
async def search_items(keyword: str, max_results: int = 5) -> str:
    """在商城中搜索商品。keyword 为中文关键词（空串表示浏览在售商品）；
    返回匹配商品的 JSON 数组，字段：id、name、price（单位：分）、stock、brand、category。"""
    params = {"pageNo": 1, "pageSize": 20}
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{settings.item_service_url}/items/page", params=params)
        resp.raise_for_status()
        rows = (resp.json() or {}).get("list") or []

    kw = (keyword or "").strip().lower()
    hits = [
        x for x in rows
        if not kw or kw in f"{x.get('name', '')}{x.get('brand', '')}{x.get('category', '')}".lower()
    ]
    hits = hits[: max(1, min(max_results, 10))]

    return json.dumps(
        [{"id": x.get("id"), "name": x.get("name"), "price": x.get("price"),
          "stock": x.get("stock"), "brand": x.get("brand"), "category": x.get("category")}
         for x in hits],
        ensure_ascii=False,
    )
