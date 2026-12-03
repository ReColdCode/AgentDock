"""Task5 新工具单测：cart.list / order.get / order.create / stats.sales。
HTTP 层 respx 打桩；统一断言：请求经过网关且带 JWT。"""
import json

import pytest
import respx

from app.config import settings

GW = settings.mall_gateway_url


def _login_ok():
    import base64
    import time
    payload = base64.urlsafe_b64encode(
        json.dumps({"userId": 1, "exp": int(time.time()) + 1800}).encode()
    ).decode().rstrip("=")
    respx.post(f"{GW}/users/login").respond(200, json={"token": f"h.{payload}.s"})


CART = [{"id": 10, "itemId": 1, "num": 2, "name": "小米 Redmi Buds6 悦耳版 蓝牙耳机",
         "spec": "白色 入耳式", "price": 19900, "newPrice": 17900, "stock": 500, "status": 1}]


# ---------------- cart.list ----------------
@respx.mock
@pytest.mark.asyncio
async def test_cart_list_maps_and_computes_subtotal(monkeypatch):
    monkeypatch.setattr(settings, "mall_agent_password", "agent123")
    _login_ok()
    route = respx.get(f"{GW}/carts").respond(200, json=CART)

    from app.tools.cart import list_cart
    data = json.loads(await list_cart.ainvoke({}))

    assert route.calls.last.request.headers.get("authorization"), "应带 JWT 过网关"
    assert data[0]["subtotal"] == 39800, "小计 = price*num（快照价）"
    assert data[0]["newPrice"] == 17900, "现价应透传（Agent 可提示用户价格变化）"
    assert "image" not in data[0], "图片等冗余字段不应进上下文"


# ---------------- order.get ----------------
@respx.mock
@pytest.mark.asyncio
async def test_order_get_maps_header_fields(monkeypatch):
    monkeypatch.setattr(settings, "mall_agent_password", "agent123")
    _login_ok()
    respx.get(f"{GW}/orders/123").respond(200, json={
        "id": 123, "totalFee": 39800, "paymentType": 1, "userId": 1,
        "status": 1, "createTime": "2026-12-03T15:00:00"})

    from app.tools.trade import get_order
    out = json.loads(await get_order.ainvoke({"order_id": 123}))

    assert out["id"] == 123
    assert out["totalFee"] == 39800
    assert out["statusText"] == "未付款", "状态码应翻译成中文，省 LLM 的猜"


# ---------------- order.create ----------------
@respx.mock
@pytest.mark.asyncio
async def test_order_create_posts_camelcase_body(monkeypatch):
    monkeypatch.setattr(settings, "mall_agent_password", "agent123")
    _login_ok()
    route = respx.post(f"{GW}/orders").respond(200, json=123)

    from app.tools.trade import create_order
    out = json.loads(await create_order.ainvoke(
        {"address_id": 1, "payment_type": 1,
         "details_json": json.dumps([{"itemId": 1, "num": 2}], ensure_ascii=False)}))

    sent = json.loads(route.calls.last.request.content)
    assert sent == {"addressId": 1, "paymentType": 1, "details": [{"itemId": 1, "num": 2}]}, \
        "请求体必须是 Spring 侧 camelCase 契约"
    assert out == {"orderId": 123}


@respx.mock
@pytest.mark.asyncio
async def test_order_create_rejects_bad_json(monkeypatch):
    monkeypatch.setattr(settings, "mall_agent_password", "agent123")
    _login_ok()
    from app.tools.trade import create_order
    with pytest.raises(Exception):
        await create_order.ainvoke({"address_id": 1, "payment_type": 1, "details_json": "不是JSON"})


# ---------------- stats.sales ----------------
PAGE = {"total": 3, "list": [
    {"id": 1, "name": "耳机A", "category": "耳机", "brand": "小米", "price": 19900, "sold": 100, "status": 1},
    {"id": 2, "name": "键盘B", "category": "键盘", "brand": "罗技", "price": 79900, "sold": 300, "status": 1},
    {"id": 3, "name": "手机C", "category": "手机", "brand": "荣耀", "price": 369900, "sold": 200, "status": 1},
]}


@respx.mock
@pytest.mark.asyncio
async def test_stats_sales_sorts_by_sold_desc():
    respx.get(f"{settings.item_service_url}/items/page").respond(200, json=PAGE)

    from app.tools.stats import sales_stats
    data = json.loads(await sales_stats.ainvoke({"top_n": 3}))

    assert [d["name"] for d in data] == ["键盘B", "手机C", "耳机A"], "按销量降序"
    assert data[0]["estGmv"] == 300 * 79900, "估算 GMV = sold*price"


@respx.mock
@pytest.mark.asyncio
async def test_stats_sales_category_filter_and_topn():
    respx.get(f"{settings.item_service_url}/items/page").respond(200, json=PAGE)

    from app.tools.stats import sales_stats
    data = json.loads(await sales_stats.ainvoke({"top_n": 5, "category": "耳机"}))

    assert [d["name"] for d in data] == ["耳机A"], "类目过滤生效"


# ---------------- catalog 登记 ----------------
def test_catalog_registers_new_tools_with_risk():
    from app.tools.catalog import TOOL_CATALOG
    assert TOOL_CATALOG["cart.list"]["risk"] == "ro"
    assert TOOL_CATALOG["order.get"]["risk"] == "ro"
    assert TOOL_CATALOG["order.create"]["risk"] == "wr", "下单是写操作，必须红标"
    assert TOOL_CATALOG["stats.sales"]["risk"] == "ro"
    for name in ("cart.list", "order.get", "order.create", "stats.sales"):
        assert TOOL_CATALOG[name]["domain"], f"{name} 必须登记所属域"
