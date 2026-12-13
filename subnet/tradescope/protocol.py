"""TradeScope SEA 子网协议（bittensor SDK v11）。

v11 已移除 Axon / Dendrite / Synapse：矿工与验证者之间是普通 HTTP，
请求用 bt.http_auth.sign / verify 做 hotkey 签名，链上只保存矿工的 ip:port。

验证者 -> 矿工  POST /packet
    {"task_id": str, "task": {...}, "timeout": float}
矿工 -> 验证者
    {"task_id": str, "packet": {...11 字段...}, "engine": str, "submitted_at": str}

packet 的 11 个字段与网页「矿工的提交字段有哪些？」一一对应。
"""

from __future__ import annotations

PACKET_PATH = "/packet"

FIELDS = [
    "event_id",
    "event_description",
    "sources",
    "affected_entities",
    "transmission_path",
    "supporting_evidence",
    "exposure_conditions",
    "counterevidence",
    "unsupported_inferences",
    "confidence_status",
    "information_gain",
]

# event_description 内的事实主张列表键名
FACTS_KEY = "facts"

CONDITION_KINDS = ("geo", "time", "business")