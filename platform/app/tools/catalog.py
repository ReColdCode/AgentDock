"""工具目录（平台资产）：name → {tool, risk}——校验与治理的统一挂点。

约定（docs/notes/03 第5节）：工具名"域.动作"命名空间；新域在此登记。
"""
from typing import Any

from app.tools.items import search_items

# risk: ro=只读 / wr=写（写工具是未来审批与幂等治理的挂点）
TOOL_CATALOG: dict[str, dict[str, Any]] = {
    "item.search": {"tool": search_items, "risk": "ro", "domain": "商品域"},
    # 阶段1 Task5 将登记: item.get / cart.list / order.get / order.create ...
}
