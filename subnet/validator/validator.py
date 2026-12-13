#!/usr/bin/env python3
"""TradeScope SEA 验证者（bittensor SDK v11）。

1. 读元图确认自己的 UID、质押与验证许可；
2. 找出链上发布了 ip:port 的矿工，用 bt.http_auth 签名后发出同一道任务；
3. 用确定性规则回查证据、按 11 个子项评分，通过准入的数据包写入本地数据库；
4. 边际增量：后入库的重复事实/关联不再计增量分；
5. EMA 平滑后归一化为权重，用 bt.SetWeights 提交（commit-reveal 由 SDK 自动处理）。

教学链默认使用模拟接收时间（语料事件发生在 2026-11-02），--real-clock 改用真实时间。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tradescope import corpus, packet as P, scoring  # noqa: E402
from tradescope.chain import (  # noqa: E402
    LOCALNET_DIR,
    default_netuid,
    default_network,
    fetch_metagraph,
    hotkey_ss58,
    load_wallet,
)
from tradescope.protocol import PACKET_PATH  # noqa: E402

EMA_ALPHA = 0.3
TIMEOUT = 10.0
STATE_FILE = LOCALNET_DIR / "validator_state.json"
SIM_RECEIVED_AT = "2026-11-02T13:00:00+07:00"
TASK_ID = "VN-FLOOD-2026-11"


def query_miner(wallet, neuron, task):
    import bittensor as bt

    body = json.dumps({"task_id": task["task_id"], "task": task, "timeout": TIMEOUT}, ensure_ascii=False).encode()
    headers = bt.http_auth.sign(wallet, method="POST", path=PACKET_PATH, body=body, receiver_ss58=neuron.hotkey)
    headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"http://{neuron.axon}{PACKET_PATH}", data=body, headers=headers, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT + 1) as r:
            return json.loads(r.read()), time.time() - t0, ""
    except urllib.error.HTTPError as e:
        return None, time.time() - t0, f"HTTP {e.code}"
    except Exception as e:
        return None, time.time() - t0, type(e).__name__


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"db": {}, "ema": {}}


def dims(detail):
    e = detail["source_authenticity"] + detail["fact_consistency"] + detail["source_independence"]
    t = detail["entity_identification"] + detail["link_evidence"] + detail["exposure_scope"] + detail["inference_boundary"]
    u = detail["information_gain"] + detail["timeliness"] + detail["correction_value"]
    return e, t, u


def show_weights(network, netuid, my_uid):
    import bittensor as bt

    rows = bt.Subtensor(network).weights.weights(netuid)
    print(f"\n⛓️ 链上生效权重（验证者 UID {my_uid}）：", rows.get(my_uid) or "（暂无，可能仍在 reveal 周期）")


def main():
    ap = argparse.ArgumentParser(description="TradeScope SEA 验证者（bittensor v11）")
    ap.add_argument("--wallet", default=os.getenv("TS_VALIDATOR_WALLET", "ts_validator"))
    ap.add_argument("--hotkey", default="default")
    ap.add_argument("--network", default=default_network())
    ap.add_argument("--netuid", type=int, default=default_netuid())
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--keep-state", action="store_true", help="沿用上次保存的数据库与 EMA")
    ap.add_argument("--score-only", action="store_true", help="只评分，不提交权重")
    ap.add_argument("--show-weights", action="store_true")
    ap.add_argument("--real-clock", action="store_true", help="用真实接收时间计算时效分")
    ap.add_argument("--received-at", default=SIM_RECEIVED_AT)
    args = ap.parse_args()

    import bittensor as bt

    wallet = load_wallet(args.wallet, args.hotkey)
    my_hk = hotkey_ss58(wallet)
    mg = fetch_metagraph(args.network, args.netuid)
    me = next((n for n in mg.neurons if n.hotkey == my_hk), None)
    if me is None:
        sys.exit(f"❌ 验证者 hotkey 未在 netuid {args.netuid} 注册")
    print(f"🔑 验证者 UID {me.uid} 质押 {me.alpha_stake} 许可={me.validator_permit} 区块 #{mg.block}")
    if args.show_weights:
        return show_weights(args.network, args.netuid, me.uid)
    if not me.validator_permit:
        print("⚠️ 没有验证许可：可评分，但链会拒绝提交权重")

    miners = [n for n in mg.neurons if n.axon and n.uid != me.uid]
    if not miners:
        sys.exit("❌ 元图里没有发布端点的矿工，先启动 miner.py --serve")
    print(f"📡 矿工 {len(miners)} 个：" + "，".join(f"UID {n.uid}@{n.axon}" for n in miners))

    state = load_state() if args.keep_state else {"db": {}, "ema": {}}
    db, ema = state["db"], state["ema"]
    task = corpus.task(TASK_ID)
    received = time.strftime("%Y-%m-%dT%H:%M:%S+07:00") if args.real_clock else args.received_at

    for rnd in range(1, args.rounds + 1):
        print(f"\n📝 第 {rnd} 轮 {TASK_ID}：{task['question']}（接收时间 {received}）")
        for n in miners:
            resp, lat, err = query_miner(wallet, n, task)
            if resp is None:
                score, reason = 0.0, f"没有拿到结果（{err}）"
                detail = None
            else:
                score, detail = scoring.score_packet(resp.get("packet"), task, db, received)
                reason = detail["gate_reason"]
                if detail["gate_passed"]:
                    scoring.accept(db, resp["packet"], detail)
            key = str(n.uid)
            prev = ema.get(key, 0.0)
            ema[key] = round(EMA_ALPHA * score + (1 - EMA_ALPHA) * prev, 4)
            line = f"   UID {n.uid:<3} {lat:5.2f}s 本轮 {score:6.2f} EMA {prev:.2f}→{ema[key]:.2f}  {reason}"
            if detail and detail["gate_passed"]:
                e, t, u = dims(detail)
                line += f"  [证据 {e:.1f}/35 传导 {t:.1f}/45 效用 {u:.1f}/20]"
            print(line, flush=True)

    LOCALNET_DIR.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2))

    uids = [n.uid for n in miners]
    raw = [ema.get(str(u), 0.0) for u in uids]
    total = sum(raw)
    weights = [x / total for x in raw] if total > 0 else [0.0] * len(raw)
    print("\n📊 归一化权重：" + "，".join(f"UID {u}={w:.3f}" for u, w in zip(uids, weights)))
    if args.score_only:
        print("（--score-only：本次不提交权重）")
        return
    if total == 0:
        sys.exit("⚠️ 全零分，不提交全零权重")

    client = bt.Subtensor(args.network)
    cr = client.subnets.commit_reveal_enabled(args.netuid)
    print(f"⛓️ 提交权重（commit-reveal={cr}）……")
    res = client.execute(bt.SetWeights(netuid=args.netuid, uids=uids, weights=weights), wallet)
    if res.success:
        print(f"✅ 链上已接受 区块 {res.block_hash}；开启 commit-reveal 时稍后用 --show-weights 读回")
    else:
        print(f"❌ 链上拒绝：{res.error.code} — {res.error.remediation}")
        sys.exit(1)


if __name__ == "__main__":
    main()