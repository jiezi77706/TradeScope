#!/usr/bin/env python3
"""TradeScope SEA 矿工（bittensor SDK v11）。

1. 启动 HTTP 服务 POST /packet，用 bt.http_auth.verify 校验请求签名；
2. 查链上元图，只服务有验证许可（validator_permit）的验证者，其余 401/403；
3. 按 --strategy 从语料构造 Risk Map Packet 返回（教学策略，真实矿工替换此处）；
4. --serve 时把本机 ip:port 发布到链上（bt.ServeAxon），验证者才能从元图找到你。

链上拒绝 127.0.0.1，所以默认发布局域网 IP。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tradescope import corpus, strategies  # noqa: E402
from tradescope.chain import (  # noqa: E402
    default_netuid,
    default_network,
    fetch_metagraph,
    hotkey_ss58,
    lan_ip,
    load_wallet,
)
from tradescope.protocol import PACKET_PATH  # noqa: E402

TIMEOUT = 10.0


class PermitCache:
    def __init__(self, network: str, netuid: int, ttl: float = 60.0):
        self.network, self.netuid, self.ttl = network, netuid, ttl
        self._permitted: set = set()
        self._at = 0.0
        self._lock = threading.Lock()

    def permitted(self) -> set:
        with self._lock:
            if time.time() - self._at > self.ttl:
                mg = fetch_metagraph(self.network, self.netuid)
                self._permitted = {n.hotkey for n in mg.neurons if n.validator_permit}
                self._at = time.time()
            return self._permitted


def make_handler(my_hotkey: str, permits: PermitCache, strategy: str):
    import bittensor as bt

    last_packet = {}

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, obj: dict):
            raw = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            if self.path != PACKET_PATH:
                return self._send(404, {"error": "not found"})
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            try:
                caller = bt.http_auth.verify(
                    dict(self.headers), body, method="POST", path=self.path, self_hotkey_ss58=my_hotkey
                )
            except bt.http_auth.AuthError as e:
                return self._send(401, {"error": str(e)})
            if caller.hotkey_ss58 not in permits.permitted():
                return self._send(403, {"error": "caller has no validator permit on this subnet"})

            try:
                req = json.loads(body)
                task_id = req["task_id"]
                if task_id not in corpus.TASKS:
                    return self._send(400, {"error": f"unknown task {task_id}"})
                if strategy == "duplicate" and task_id in last_packet:
                    pkt = last_packet[task_id]
                else:
                    pkt = strategies.build_packet(strategy, task_id)
                    last_packet[task_id] = pkt
            except Exception:
                traceback.print_exc()
                return self._send(500, {"error": "miner internal error"})

            print(f"📥 {task_id} strategy={strategy} from {caller.hotkey_ss58[:10]}…", flush=True)
            self._send(200, {"task_id": task_id, "packet": pkt,
                             "engine": f"teaching:{strategy}",
                             "submitted_at": time.strftime("%Y-%m-%dT%H:%M:%S+07:00")})

        def log_message(self, *_):
            pass

    return Handler


def serve_on_chain(wallet, network: str, netuid: int, ip: str, port: int):
    import bittensor as bt

    mg = fetch_metagraph(network, netuid)
    me = next((n for n in mg.neurons if n.hotkey == hotkey_ss58(wallet)), None)
    if me is None:
        sys.exit(f"❌ hotkey 未在 netuid {netuid} 注册，先运行 scripts/setup_localnet.sh")
    if me.axon == f"{ip}:{port}":
        print(f"ℹ️ 链上已登记 {me.axon}（UID {me.uid}）")
        return
    res = bt.Subtensor(network).execute(bt.ServeAxon(netuid=netuid, ip=ip, port=port), wallet)
    if not res.success:
        sys.exit(f"❌ 发布端点失败：{res.error.code} — {res.error.remediation}")
    print(f"✅ 已把 {ip}:{port} 写上链（UID {me.uid}），区块 {res.block_hash}")


def main():
    ap = argparse.ArgumentParser(description="TradeScope SEA 矿工（bittensor v11）")
    ap.add_argument("--wallet", default=os.getenv("TS_MINER_WALLET", "ts_miner"))
    ap.add_argument("--hotkey", default=os.getenv("TS_MINER_HOTKEY", "default"))
    ap.add_argument("--network", default=default_network())
    ap.add_argument("--netuid", type=int, default=default_netuid())
    ap.add_argument("--port", type=int, default=8101)
    ap.add_argument("--strategy", default="full", choices=strategies.STRATEGIES)
    ap.add_argument("--external-ip", default="")
    ap.add_argument("--serve", action="store_true", help="启动前把 ip:port 发布到链上")
    args = ap.parse_args()

    wallet = load_wallet(args.wallet, args.hotkey)
    my_hk = hotkey_ss58(wallet)
    ip = args.external_ip or lan_ip()
    if args.serve:
        serve_on_chain(wallet, args.network, args.netuid, ip, args.port)

    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer(("0.0.0.0", args.port), make_handler(my_hk, PermitCache(args.network, args.netuid), args.strategy))
    print(f"🚀 矿工启动 hotkey={my_hk[:12]}… strategy={args.strategy} 监听 0.0.0.0:{args.port} 对外 {ip}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")


if __name__ == "__main__":
    main()