"""Risk Map Packet 的结构校验、证据回查与指纹。全部为确定性规则，不调用模型。"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List

from . import corpus
from .protocol import CONDITION_KINDS, FACTS_KEY, FIELDS


def schema_errors(packet: Any) -> List[str]:
    if not isinstance(packet, dict):
        return ["packet 不是对象"]
    errs = [f"缺少字段：{f}" for f in FIELDS if f not in packet]
    if errs:
        return errs
    if not isinstance(packet["sources"], list) or not packet["sources"]:
        errs.append("sources 为空")
    if not isinstance(packet["event_description"].get(FACTS_KEY), list):
        errs.append("event_description.facts 缺失")
    if not isinstance(packet["transmission_path"], list):
        errs.append("transmission_path 不是列表")
    if not isinstance(packet["supporting_evidence"], list):
        errs.append("supporting_evidence 不是列表")
    if not isinstance(packet["exposure_conditions"], dict):
        errs.append("exposure_conditions 不是对象")
    if not isinstance(packet["unsupported_inferences"], list):
        errs.append("unsupported_inferences 不是列表")
    if not isinstance(packet["counterevidence"], list):
        errs.append("counterevidence 不是列表")
    if not isinstance(packet["confidence_status"], dict):
        errs.append("confidence_status 不是对象")
    if not isinstance(packet["information_gain"], dict):
        errs.append("information_gain 不是对象")
    src_ids = {s.get("source_id") for s in packet["sources"] if isinstance(s, dict)}
    for c in packet["event_description"].get(FACTS_KEY, []):
        if c.get("source_id") not in src_ids:
            errs.append(f"主张 {c.get('claim_id')} 的来源未列入 sources")
    ev_links = {e.get("link_id") for e in packet["supporting_evidence"]}
    for l in packet["transmission_path"]:
        if l.get("link_id") not in ev_links:
            errs.append(f"关联 {l.get('link_id')} 缺少 supporting_evidence")
    return errs


def citation_ok(source_id: str, quote: str) -> bool:
    d = corpus.doc(source_id)
    return bool(d) and isinstance(quote, str) and len(quote.strip()) >= 4 and quote in d["text"]


def claims(packet: Dict) -> List[Dict]:
    return packet["event_description"].get(FACTS_KEY, [])


def evidence_for(packet: Dict, link_id: str):
    return next((e for e in packet["supporting_evidence"] if e.get("link_id") == link_id), None)


def claim_supported(claim: Dict) -> bool:
    if not citation_ok(claim.get("source_id", ""), claim.get("quote", "")):
        return False
    quote = claim["quote"]
    return all(str(claim[k]) in quote for k in ("time", "place", "value") if claim.get(k))


def link_supported(packet: Dict, link: Dict, task: Dict) -> bool:
    ev = evidence_for(packet, link.get("link_id", ""))
    if not ev or not citation_ok(ev.get("source_id", ""), ev.get("quote", "")):
        return False
    if link.get("mechanism") not in task["allowed_mechanisms"]:
        return False
    return str(link.get("time_from", "")) <= str(link.get("time_to", ""))


def valid_sources(packet: Dict) -> List[Dict]:
    return [s for s in packet["sources"] if citation_ok(s.get("source_id", ""), s.get("quote", ""))]


def origins(packet: Dict) -> set:
    out = set()
    for s in valid_sources(packet):
        d = corpus.doc(s["source_id"])
        if d:
            out.add(d["origin"])
    return out


def _canon(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def claim_key(c: Dict) -> str:
    return _canon([c.get("entity"), c.get("time"), c.get("place"), c.get("value")])


def link_key(l: Dict) -> str:
    return _canon([l.get("from"), l.get("to"), l.get("mechanism")])


def item_keys(packet: Dict) -> set:
    return {("fact", claim_key(c)) for c in claims(packet)} | {
        ("link", link_key(l)) for l in packet["transmission_path"]
    }


def fingerprint(packet: Dict) -> str:
    payload = {
        "event_id": packet.get("event_id"),
        "facts": sorted(claim_key(c) for c in claims(packet)),
        "links": sorted(link_key(l) for l in packet["transmission_path"]),
        "sources": sorted(s.get("source_id", "") for s in packet["sources"]),
    }
    return hashlib.sha256(_canon(payload).encode()).hexdigest()