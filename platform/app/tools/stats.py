"""运营域工具。stats.sales 阶段1 用商品 sold 字段聚合（真实订单量积累后，
阶段3 评测子系统切换为 order_detail 真实成交聚合——黑盒断言不变，实现可替换）。"""
import json

import httpx
from langchain.tools import tool

from app.config import settings


@tool("stats.sales")
async def sales_stats(top_n: int = 5, category: str = "") -> str:
    """运营统计：全店热销商品排行（按历史销量 sold 降序）。
    top_n=取前 N 名（默认5，上限10）；category=可选类目过滤（如"耳机"，空串为全店）。
    返回 JSON 数组：name、category、brand、sold（累计销量）、price（分）、estGmv（估算销售额=sold×price，分）。
    注意 estGmv 是基于当前售价的估算值，非财务口径。"""
    params = {"pageNo": 1, "pageSize": 50}
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.get(f"{settings.item_service_url}/items/page", params=params)
        resp.raise_for_status()
        rows = (resp.json() or {}).get("list") or []

    cat = (category or "").strip()
    if cat:
        rows = [x for x in rows if x.get("category") == cat]
    rows.sort(key=lambda x: x.get("sold") or 0, reverse=True)
    rows = rows[: max(1, min(top_n, 10))]

    return json.dumps(
        [{"name": x.get("name"), "category": x.get("category"), "brand": x.get("brand"),
          "sold": x.get("sold"), "price": x.get("price"),
          "estGmv": (x.get("sold") or 0) * (x.get("price") or 0)}
         for x in rows],
        ensure_ascii=False,
    )
