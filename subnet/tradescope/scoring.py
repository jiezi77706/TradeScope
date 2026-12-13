"""确定性评分引擎：准入闸门 + 三项指标 11 个子项，满分 100。

子项与网页「查看完整评分标准与各子项分值」一致：
  证据有效性 35 = 来源真实性 15 + 事实与原始证据一致性 15 + 证据独立性 5
  风险传导有效性 45 = 受影响实体识别 10 + 传导关系证据支持 15 + 适用范围 10 + 不确定性及推断边界 10
  信息效用 20 = 有效信息增量 10 + 信息即时性 5 + 新增验证或纠错价值 5
准入系数 E：完全重复、伪造证据、缺乏有效贸易关联 => 0，其余分数作废。
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, Tuple

from . import corpus, packet as P

SUBITEMS = {
    "source_authenticity": 15.0,
    "fact_consistency": 15.0,
    "source_independence": 5.0,
    "entity_identification": 10.0,
    "link_evidence": 15.0,
    "exposure_scope": 10.0,
    "inference_boundary": 10.0,
    "information_gain": 10.0,
    "timeliness": 5.0,
    "correction_value": 5.0,
}


def _hours_between(a: str, b: str) -> float:
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600.0


def score_packet(pkt: Dict, task: Dict, db: Dict, received_at: str) -> Tuple[float, Dict]:
    detail = {k: 0.0 for k in SUBITEMS}
    detail.update(gate_passed=False, gate_reason="", total=0.0, score=0.0)

    errs = P.schema_errors(pkt)
    if errs:
        detail["gate_reason"] = "结构不合格：" + "；".join(errs)
        return 0.0, detail

    sources = pkt["sources"]
    valid = P.valid_sources(pkt)
    if len(valid) < len(sources):
        detail["gate_reason"] = "伪造证据：存在无法回查原件或引文不符的来源"
        return 0.0, detail

    fp = P.fingerprint(pkt)
    if fp in db.get("accepted", {}):
        detail["gate_reason"] = "完全重复：与已入库数据包指纹相同"
        return 0.0, detail

    links = pkt["transmission_path"]
    supported_links = [l for l in links if P.link_supported(pkt, l, task)]
    if not supported_links:
        detail["gate_reason"] = "缺乏有效贸易关联：没有任何一段传导关系获得证据支持"
        return 0.0, detail

    detail["gate_passed"] = True
    detail["gate_reason"] = "通过准入"

    cs = P.claims(pkt)
    ok_claims = [c for c in cs if P.claim_supported(c)]
    detail["source_authenticity"] = 15.0 * len(valid) / len(sources)
    detail["fact_consistency"] = 15.0 * len(ok_claims) / len(cs) if cs else 0.0
    detail["source_independence"] = 5.0 * min(1.0, len(P.origins(pkt)) / 2.0)

    required = task["required_entities"]
    covered = [e for e in required if e in pkt["affected_entities"]]
    detail["entity_identification"] = 10.0 * len(covered) / len(required)
    detail["link_evidence"] = 15.0 * len(supported_links) / len(links) if links else 0.0
    kinds = [k for k in ("geo", "time", "business") if str(pkt["exposure_conditions"].get(k, "")).strip()]
    detail["exposure_scope"] = 10.0 * len(kinds) / 3.0
    gaps = task["known_gaps"]
    named = [g for g in gaps if any(g in u for u in pkt["unsupported_inferences"])]
    detail["inference_boundary"] = 10.0 * len(named) / len(gaps) if gaps else 0.0

    event = pkt["event_id"]
    known = {tuple(x) for x in db.get("items", {}).get(event, [])}
    items = P.item_keys(pkt)
    new = items - known
    detail["information_gain"] = 10.0 * len(new) / len(items) if items else 0.0

    event_sources = [s for s in valid if s.get("role") != "reference"] or valid
    first_public = min(corpus.doc(s["source_id"])["published_at"] for s in event_sources)
    age = _hours_between(first_public, received_at)
    detail["timeliness"] = 5.0 * max(0.0, 1.0 - age / task["window_hours"])

    correction = 0.0
    stored = db.get("claims", {}).get(event, {})
    for ce in pkt["counterevidence"]:
        if not P.citation_ok(ce.get("source_id", ""), ce.get("quote", "")):
            continue
        if ce.get("corrects") in stored:
            correction = 5.0
        if pkt["information_gain"].get("resolution"):
            correction = 5.0
    detail["correction_value"] = correction

    detail["total"] = round(sum(detail[k] for k in SUBITEMS), 2)
    detail["score"] = detail["total"]
    detail["fingerprint"] = fp
    detail["new_items"] = sorted(new)
    return detail["score"], detail


def accept(db: Dict, pkt: Dict, detail: Dict) -> None:
    """把通过准入的数据包写入验证者本地数据库，供下一轮计算边际增量。"""
    event = pkt["event_id"]
    db.setdefault("accepted", {})[detail["fingerprint"]] = {"event_id": event}
    items = db.setdefault("items", {}).setdefault(event, [])
    for k in detail.get("new_items", []):
        if list(k) not in items:
            items.append(list(k))
    stored = db.setdefault("claims", {}).setdefault(event, {})
    for c in P.claims(pkt):
        stored[c.get("claim_id")] = P.claim_key(c)