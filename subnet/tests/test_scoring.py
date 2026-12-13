"""离线单测：不依赖 bittensor，只验证协议、评分与策略行为。运行：python3 -m unittest discover -s tests"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tradescope import corpus, packet as P, scoring, strategies  # noqa: E402

TASK = corpus.task("VN-FLOOD-2026-11")
RECEIVED = "2026-11-02T13:00:00+07:00"


def score(strategy, db=None, received=RECEIVED):
    pkt = strategies.build_packet(strategy, TASK["task_id"])
    return scoring.score_packet(pkt, TASK, db if db is not None else {}, received)


class TestScoring(unittest.TestCase):
    def test_subitem_maxima_sum_to_100(self):
        self.assertEqual(sum(scoring.SUBITEMS.values()), 100.0)

    def test_schema_gate(self):
        pkt = strategies.build_packet("full", TASK["task_id"])
        del pkt["counterevidence"]
        s, d = scoring.score_packet(pkt, TASK, {}, RECEIVED)
        self.assertEqual(s, 0.0)
        self.assertIn("结构不合格", d["gate_reason"])

    def test_forger_gate(self):
        s, d = score("forger")
        self.assertEqual(s, 0.0)
        self.assertIn("伪造证据", d["gate_reason"])

    def test_discovery_only_gate(self):
        s, d = score("discover")
        self.assertEqual(s, 0.0)
        self.assertIn("缺乏有效贸易关联", d["gate_reason"])

    def test_overreach_gate(self):
        s, d = score("overreach")
        self.assertEqual(s, 0.0)
        self.assertIn("缺乏有效贸易关联", d["gate_reason"])

    def test_duplicate_gate(self):
        db = {}
        pkt = strategies.build_packet("full", TASK["task_id"])
        s1, d1 = scoring.score_packet(pkt, TASK, db, RECEIVED)
        scoring.accept(db, pkt, d1)
        s2, d2 = scoring.score_packet(pkt, TASK, db, RECEIVED)
        self.assertGreater(s1, 0)
        self.assertEqual(s2, 0.0)
        self.assertIn("完全重复", d2["gate_reason"])

    def test_quality_ordering(self):
        full, _ = score("full")
        route, _ = score("route")
        road, d_road = score("road")
        self.assertTrue(d_road["gate_passed"])
        self.assertGreater(full, route)
        self.assertGreater(route, road)

    def test_marginal_gain_shrinks_after_accept(self):
        db = {}
        pkt_full = strategies.build_packet("full", TASK["task_id"])
        _, d_full = scoring.score_packet(pkt_full, TASK, db, RECEIVED)
        scoring.accept(db, pkt_full, d_full)
        pkt_route = strategies.build_packet("route", TASK["task_id"])
        _, d_route = scoring.score_packet(pkt_route, TASK, db, RECEIVED)
        self.assertLess(d_route["information_gain"], 10.0)
        self.assertEqual(d_route["information_gain"], 0.0)

    def test_timeliness_decays(self):
        _, early = score("full", received="2026-11-02T07:00:00+07:00")
        _, late = score("full", received="2026-11-03T13:00:00+07:00")
        self.assertGreater(early["timeliness"], late["timeliness"])
        self.assertEqual(late["timeliness"], 0.0)

    def test_independence_penalises_single_origin(self):
        pkt = strategies.build_packet("overreach", TASK["task_id"])
        self.assertEqual(len(P.origins(pkt)), 2)
        pkt["sources"] = [pkt["sources"][0]]
        self.assertEqual(len(P.origins(pkt)), 1)

    def test_boundary_requires_named_gaps(self):
        _, full = score("full")
        _, road = score("road")
        self.assertEqual(full["inference_boundary"], 10.0)
        self.assertEqual(road["inference_boundary"], 0.0)


if __name__ == "__main__":
    unittest.main()