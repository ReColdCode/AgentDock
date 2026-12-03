"""购物车域工具：走网关 + JWT（mall_client 统一鉴权，本文件只管业务语义）。"""
import json

from langchain.tools import tool

from app.tools.mall_client import mall_client


@tool("cart.list")
async def list_cart() -> str:
    """查看当前用户（服务账号 jack）的购物车。无参数。
    返回条目 JSON 数组：id、itemId、name、spec、price（入车价，分）、newPrice（现价，分）、
    num、subtotal（小计=入车价×数量，分）。
    注意：newPrice 与 price 不同说明商品已改价，应提醒用户。"""
    resp = await mall_client.request("GET", "/carts")
    resp.raise_for_status()
    items = resp.json() or []

    return json.dumps(
        [{"id": x.get("id"), "itemId": x.get("itemId"), "name": x.get("name"),
          "spec": x.get("spec"), "price": x.get("price"), "newPrice": x.get("newPrice"),
          "num": x.get("num"), "subtotal": (x.get("price") or 0) * (x.get("num") or 0)}
         for x in items],
        ensure_ascii=False,
    )
