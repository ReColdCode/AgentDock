"""工具目录（平台资产）：name → {tool, risk}——校验与治理的统一挂点。

约定（docs/notes/03 第5节）：工具名"域.动作"命名空间；新域在此登记。
"""
from typing import Any

from app.tools.items import search_items
from app.tools.cart import list_cart
from app.tools.trade import get_order, create_order
from app.tools.stats import sales_stats

# risk: ro=只读 / wr=写（写工具是未来审批与幂等治理的挂点）
TOOL_CATALOG: dict[str, dict[str, Any]] = {
    "item.search":   {"tool": search_items, "risk": "ro", "domain": "商品域"},
    "cart.list":     {"tool": list_cart,    "risk": "ro", "domain": "购物车域"},
    "order.get":     {"tool": get_order,    "risk": "ro", "domain": "交易域"},
    "order.create":  {"tool": create_order, "risk": "wr", "domain": "交易域"},
    "stats.sales":   {"tool": sales_stats,  "risk": "ro", "domain": "运营域"},
}
