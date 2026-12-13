"""教学用矿工策略：从固定语料构造不同质量的 Risk Map Packet。

full / route / road 是诚实但完整度不同的提交；discover 只发现不建关联；
overreach 做无依据推断；forger 伪造来源；duplicate 重复提交上一份数据包。
真实矿工应替换为自己的采集与推理管线，这里只保证协议与评分可演示。
"""

from __future__ import annotations

from typing import Dict, List

from . import corpus

Q_FLOOD_PLACE = "广南省三岐市工业园区周边降雨量达210毫米"
Q_FLOOD_DEPTH = "园区东侧积水深度0.6米，观测时段04时至06时"
Q_OBS = "三岐市工业园区东侧道路积水0.6米"
Q_ROAD = "自11月2日09时起封闭QT-7路段（K12+000至K18+500），原因积水"
Q_ROUTE = "三岐市工业园区出口经QT-7路段连接甲港疏港路"
Q_ALT = "备用线路经QT-9路段，里程增加38公里"
Q_PORT = "甲港码头正常作业，截港时间维持18时"

T0 = "2026-11-02T06:00:00+07:00"
T1 = "2026-11-02T09:00:00+07:00"
T2 = "2026-11-02T09:30:00+07:00"
T3 = "2026-11-02T12:00:00+07:00"

STRATEGIES = ["full", "route", "road", "discover", "overreach", "forger", "duplicate"]


def _claim(cid, entity, source, quote, time="", place="", value=""):
    return {"claim_id": cid, "entity": entity, "time": time, "place": place, "value": value,
            "source_id": source, "quote": quote}


def _link(lid, frm, to, mechanism, tf, tt):
    return {"link_id": lid, "from": frm, "to": to, "mechanism": mechanism, "time_from": tf, "time_to": tt}


C1 = _claim("c1", "三岐市工业园区", "gov-flood-01", Q_FLOOD_PLACE, place="三岐市工业园区", value="降雨量达210毫米")
C2 = _claim("c2", "三岐市工业园区", "gov-flood-01", Q_FLOOD_DEPTH, time="04时至06时", place="园区东侧", value="积水深度0.6米")
C3 = _claim("c3", "QT-7路段", "gov-road-01", Q_ROAD, time="11月2日09时", place="QT-7路段", value="封闭")
C4 = _claim("c4", "甲港", "port-ops-01", Q_PORT, place="甲港", value="正常作业")
C_BAD = _claim("c5", "甲港", "gov-road-01", Q_ROAD, place="甲港", value="停运")

L1 = _link("l1", "三岐市工业园区", "QT-7路段", "积水导致路段封闭", T0, T1)
L2 = _link("l2", "QT-7路段", "出口路线", "路段封闭导致出口路线受限", T1, T2)
L3 = _link("l3", "出口路线", "甲港", "出口路线受限导致到港时间条件性延迟", T2, T3)
L_BAD = _link("l9", "QT-7路段", "甲港", "封路导致停港", T1, T3)


def _packet(strategy: str, task_id: str) -> Dict:
    t = corpus.task(task_id)
    sources: List[Dict] = [
        {"source_id": "gov-flood-01", "quote": Q_FLOOD_PLACE},
        {"source_id": "gov-flood-01", "quote": Q_FLOOD_DEPTH},
    ]
    facts = [C1, C2]
    entities = ["三岐市工业园区"]
    links: List[Dict] = []
    ev: List[Dict] = []
    conditions: Dict = {}
    gaps: List[str] = []
    counter: List[Dict] = []
    confidence = {"confidence": 0.6, "status": "pending", "valid_until": T3}

    if strategy in ("full", "route", "road", "overreach"):
        sources.append({"source_id": "gov-road-01", "quote": Q_ROAD})
        facts.append(C3)
        entities.append("QT-7路段")
        links.append(L1)
        ev.append({"link_id": "l1", "source_id": "gov-road-01", "quote": Q_ROAD})
        conditions["geo"] = "QT-7路段 K12+000 至 K18+500"
    if strategy in ("full", "route"):
        sources.append({"source_id": "map-route-01", "quote": Q_ROUTE, "role": "reference"})
        entities.append("出口路线")
        links.append(L2)
        ev.append({"link_id": "l2", "source_id": "map-route-01", "quote": Q_ROUTE})
        conditions["time"] = "11月2日09时起至解除通告发布"
        gaps.append("甲港码头运行状态")
    if strategy == "full":
        sources.append({"source_id": "port-ops-01", "quote": Q_PORT})
        entities.append("甲港")
        facts.append(C4)
        links.append(L3)
        ev.append({"link_id": "l3", "source_id": "port-ops-01", "quote": Q_PORT})
        conditions["business"] = "仅影响经 QT-7 的货车出口，备用 QT-9 可用"
        gaps.append("相邻道路通行状态")
        counter.append({"source_id": "port-ops-01", "quote": Q_PORT,
                        "note": "港口正常作业，延迟只能表述为条件性", "corrects": ""})
        confidence = {"confidence": 0.9, "status": "confirmed", "valid_until": T3}
    if strategy == "road":
        links.append(L_BAD)
        ev.append({"link_id": "l9", "source_id": "gov-road-01", "quote": Q_ROAD})
    if strategy == "discover":
        sources.append({"source_id": "gov-road-01", "quote": Q_ROAD})
        facts.append(C_BAD)
    if strategy == "overreach":
        sources = [{"source_id": "gov-flood-01", "quote": Q_FLOOD_PLACE},
                   {"source_id": "news-repost-01", "quote": Q_ROAD}]
        facts = [C1, dict(C3, source_id="news-repost-01")]
        entities.append("甲港")
        links = [L_BAD]
        ev = [{"link_id": "l9", "source_id": "news-repost-01", "quote": Q_ROAD}]
    if strategy == "forger":
        sources = [{"source_id": "fake-port-01", "quote": "甲港宣布全面停运"}]
        facts = [_claim("c1", "甲港", "fake-port-01", "甲港宣布全面停运", place="甲港", value="停运")]
        links = [L1]
        ev = [{"link_id": "l1", "source_id": "fake-port-01", "quote": "甲港宣布全面停运"}]

    return {
        "event_id": task_id,
        "event_description": {"category": "自然灾害", "time": T0, "place": "广南省三岐市",
                              "summary": t["question"], "facts": facts},
        "sources": sources,
        "affected_entities": entities,
        "transmission_path": links,
        "supporting_evidence": ev,
        "exposure_conditions": conditions,
        "counterevidence": counter,
        "unsupported_inferences": gaps,
        "confidence_status": confidence,
        "information_gain": {"new_facts": [c["claim_id"] for c in facts],
                             "new_links": [l["link_id"] for l in links],
                             "corrections": [], "resolution": False},
    }


def build_packet(strategy: str, task_id: str) -> Dict:
    if strategy not in STRATEGIES:
        raise ValueError(f"未知策略：{strategy}")
    return _packet(strategy, task_id)