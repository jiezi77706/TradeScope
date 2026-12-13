#!/usr/bin/env bash
# 端到端演示：起 6 个策略矿工 -> 验证者评分并提交权重 -> 读回链上权重 -> 收尾。
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
[ -x "${PY}" ] || PY=python3
export BT_WALLET_PATH="${BT_WALLET_PATH:-$PWD/.localnet/wallets}"
export BT_NETWORK=local
NETUID="$(cat .localnet/netuid)"
mkdir -p .localnet/logs

STRATS=(full route road discover overreach forger)
PIDS=()
cleanup() { for p in "${PIDS[@]:-}"; do kill "${p}" 2>/dev/null || true; done; }
trap cleanup EXIT

i=0
for s in "${STRATS[@]}"; do
  port=$((8101 + i))
  "${PY}" miner/miner.py --hotkey "m_${s}" --port "${port}" --strategy "${s}" --serve \
    >".localnet/logs/miner_${s}.log" 2>&1 &
  PIDS+=($!)
  i=$((i + 1))
done
echo "🚀 6 个矿工已启动（端口 8101–8106），日志在 .localnet/logs/"
sleep 3

"${PY}" validator/validator.py --rounds 2
"${PY}" validator/validator.py --show-weights
echo
echo "演示结束。矿工进程已停止；状态保存在 .localnet/validator_state.json"