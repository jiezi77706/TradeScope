#!/usr/bin/env bash
# 启动本地教学链：官方镜像 ghcr.io/raofoundation/subtensor-localnet:devnet
# 传 False 开 12 秒出块模式（快速出块模式下 MEV 加密交易易因区块时代过期失败）。
set -euo pipefail
IMAGE="ghcr.io/raofoundation/subtensor-localnet:devnet"
NAME="tradescope_local_chain"

if ! command -v docker >/dev/null 2>&1; then
  echo "❌ 未找到 docker。请先安装 Docker Desktop / OrbStack / Colima 任一容器运行时。" >&2
  exit 1
fi
if docker ps --format '{{.Names}}' | grep -qx "${NAME}"; then
  echo "ℹ️ 本地链容器已在运行（ws://127.0.0.1:9944）"
  exit 0
fi
docker rm -f "${NAME}" >/dev/null 2>&1 || true
docker run -d --rm --name "${NAME}" -p 9944:9944 -p 9945:9945 "${IMAGE}" False >/dev/null

for _ in $(seq 1 30); do
  if curl -s -H "Content-Type: application/json" \
      -d '{"id":1,"jsonrpc":"2.0","method":"system_health","params":[]}' \
      http://127.0.0.1:9944 >/dev/null 2>&1; then
    echo "✅ 本地教学链就绪：ws://127.0.0.1:9944"
    exit 0
  fi
  sleep 1
done
echo "❌ 等待超时：docker logs ${NAME}" >&2
exit 1