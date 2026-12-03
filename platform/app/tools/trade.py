"""交易域工具：order.get（读）/ order.create（写——Task5 首个写工具）。

写风险治理（阶段1 约定）：
- catalog 登记 risk=wr（控制台红标，fail-closed 矩阵可见）；
- 提示词层强制"复述商品/数量/金额，用户确认后才可调用"（见 agents/*.yaml）；
- 阶段2 挂审批/幂等键（此注释即挂点路标）。
"""
import json

from langchain.tools import tool

from app.tools.mall_client import mall_client

_STATUS = {1: "未付款", 2: "已付款未发货", 3: "已发货未确认",
           4: "交易成功", 5: "交易取消", 6: "已评价"}


@tool("order.get")
async def get_order(order_id: int) -> str:
    """按订单号查询订单（订单头，不含商品明细）。order_id 为整数订单号。
    返回 JSON：id、totalFee（分）、paymentType、statusText（状态中文）、各时间戳。
    订单不存在时会抛错，应向用户说明。"""
    resp = await mall_client.request("GET", f"/orders/{order_id}")
    resp.raise_for_status()
    o = resp.json() or {}

    return json.dumps(
        {"id": o.get("id"), "totalFee": o.get("totalFee"), "paymentType": o.get("paymentType"),
         "statusText": _STATUS.get(o.get("status"), "未知"),
         "createTime": o.get("createTime"), "payTime": o.get("payTime"),
         "closeTime": o.get("closeTime")},
        ensure_ascii=False,
    )


@tool("order.create")
async def create_order(address_id: int, payment_type: int, details_json: str) -> str:
    """创建订单（写操作，不可自动撤销）。调用前【必须】已向用户复述商品清单与总金额并获其明确同意。
    参数：address_id=收货地址id（默认地址为 1）；payment_type=支付方式（1支付宝 2微信 3余额）；
    details_json=商品清单的 JSON 数组字符串，如 [{"itemId":1,"num":2}]（itemId=商品id，num=数量）。
    成功返回 {"orderId": <新订单号>}，用户可用它查询订单。失败会抛错并带原因。"""
    try:
        details = json.loads(details_json)
        assert isinstance(details, list) and details, "商品清单不能为空"
        for d in details:
            int(d["itemId"]); int(d["num"])
    except Exception as e:
        raise ValueError('details_json 必须是 [{"itemId":1,"num":2}] 形态的 JSON 数组: ' + str(e))

    resp = await mall_client.request(
        "POST", "/orders",
        json_body={"addressId": address_id, "paymentType": payment_type,
                   "details": [{"itemId": d["itemId"], "num": d["num"]} for d in details]},
    )
    resp.raise_for_status()
    return json.dumps({"orderId": resp.json()}, ensure_ascii=False)
