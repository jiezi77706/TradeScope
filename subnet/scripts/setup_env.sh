#!/usr/bin/env bash
# 准备 Python 环境：只装 bittensor（含 SDK + btcli 11.x）。
# 不要装 bittensor-cli（旧包，会把 btcli 降回 9.x）。
set -euo pipefail
cd "$(dirname "$0")/.."

if command -v uv >/dev/null 2>&1; then
  [ -d .venv ] || uv venv --python 3.12
  uv pip install --python .venv/bin/python -r requirements.txt
else
  [ -d .venv ] || python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi

echo
.venv/bin/btcli --version
echo "✅ 环境就绪。后续命令请先 source .venv/bin/activate"