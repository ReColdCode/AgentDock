"""search_items 工具单测：HTTP 层用 respx 打桩，不依赖真实商城。"""
import json

import pytest
import respx
from httpx import Response

from app.config import settings

PAGE = {"total": 2, "pages": 1, "list": [
    {"id": 1, "name": "小米 Redmi Buds6 蓝牙耳机", "price": 19900, "stock": 500,
     "brand": "小米", "category": "耳机", "spec": "白色", "sold": 10, "status": 1},
    {"id": 2, "name": "联想 拯救者 R9000P 笔记本", "price": 829900, "stock": 40,
     "brand": "联想", "category": "笔记本", "spec": "R9", "sold": 3, "status": 1},
]}


@respx.mock
@pytest.mark.asyncio
async def test_keyword_filter_and_mapping():
    from app.tools.items import search_items
    route = respx.get(f"{settings.item_service_url}/items/page")
    route.respond(200, json=PAGE)

    out = await search_items.ainvoke({"keyword": "蓝牙耳机", "max_results": 5})
    data = json.loads(out)

    assert route.called, "应该请求了商城分页接口"
    assert len(data) == 1, "关键词应过滤掉不匹配商品"
    assert data[0]["name"] == "小米 Redmi Buds6 蓝牙耳机"
    assert data[0]["price"] == 19900, "价格(分)应原样透传"
    assert set(data[0].keys()) == {"id", "name", "price", "stock", "brand", "category"}, \
        "输出字段应精简为 LLM 需要的六项"


@respx.mock
@pytest.mark.asyncio
async def test_empty_keyword_returns_all():
    from app.tools.items import search_items
    respx.get(f"{settings.item_service_url}/items/page").respond(200, json=PAGE)

    data = json.loads(await search_items.ainvoke({"keyword": ""}))
    assert len(data) == 2, "空关键词应返回全部（浏览模式）"


@respx.mock
@pytest.mark.asyncio
async def test_upstream_500_raises():
    from app.tools.items import search_items
    respx.get(f"{settings.item_service_url}/items/page").respond(500)

    with pytest.raises(Exception):
        await search_items.ainvoke({"keyword": "x"})
