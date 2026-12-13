#!/usr/bin/env bash
# TradeScope SEA 本地教学链一键初始化：
# 钱包 / 创建子网 / 注册 1 验证者 + 6 矿工 / 调短周期 / 质押取得验证许可。
# 前提：先运行 scripts/start_localnet.sh（ws://127.0.0.1:9944，12 秒出块）。
# Alice 是公开开发密钥，只能用于本地链。
set -euo pipefail
cd "$(dirname "$0")/.."
export BT_WALLET_PATH="${BT_WALLET_PATH:-$PWD/.localnet/wallets}"
export BT_NETWORK=local
BTCLI="${BTCLI:-$PWD/.venv/bin/btcli}"
[ -x "${BTCLI}" ] || BTCLI="btcli"
ALICE_SEED="0xe5be9a5092b81bca64be81d212e7f2f9eba183bb7a90954f7b76361f6edb5c0a"
STAKE_TAO="${STAKE_TAO:-30}"
MINERS=(m_full m_route m_road m_discover m_overreach m_forger)

step() { printf '\n==== %s ====\n' "$1"; }

step "1/7 检查本地链（需 12 秒出块模式）"
"${BTCLI}" query is-fast-blocks

step "2/7 准备钱包"
[ -d "${BT_WALLET_PATH}/alice" ] || "${BTCLI}" wallet regen-coldkey -w alice --no-password --seed "${ALICE_SEED}" >/dev/null
for w in ts_owner ts_validator ts_miner; do
  [ -d "${BT_WALLET_PATH}/${w}" ] || "${BTCLI}" wallet create -w "${w}" -H default --no-password >/dev/null
done
for hk in "${MINERS[@]}"; do
  [ -f "${BT_WALLET_PATH}/ts_miner/hotkeys/${hk}" ] || "${BTCLI}" wallet new-hotkey -w ts_miner -H "${hk}" >/dev/null
done

step "3/7 Alice 转测试 TAO"
"${BTCLI}" tx transfer --dest ts_owner --amount-tao 2000 -w alice -y >/dev/null
"${BTCLI}" tx transfer --dest ts_validator --amount-tao 500 -w alice -y >/dev/null
"${BTCLI}" tx transfer --dest ts_miner --amount-tao 200 -w alice -y >/dev/null

step "4/7 创建子网并启动排放"
mkdir -p .localnet
"${BTCLI}" tx register-subnet -w ts_owner -y | tee .localnet/register_subnet.txt
NETUID="$(grep -E '^\s*netuid' .localnet/register_subnet.txt | awk '{print $2}' | head -n1)"
echo "${NETUID}" > .localnet/netuid
"${BTCLI}" tx start-call --netuid "${NETUID}" -w ts_owner -y >/dev/null
echo "TradeScope 教学子网 netuid = ${NETUID}"

step "5/7 注册验证者与 6 个矿工 hotkey"
"${BTCLI}" tx burned-register --netuid "${NETUID}" -w ts_validator -H default -y
for hk in "${MINERS[@]}"; do
  "${BTCLI}" tx burned-register --netuid "${NETUID}" -w ts_miner -H "${hk}" -y
done

step "6/7 调短教学周期（tempo=10 块，权重间隔 5 块，端点间隔 1 块）"
"${BTCLI}" call AdminUtils.sudo_set_admin_freeze_window --args '{"window": 0}' --sudo -w alice -y >/dev/null
"${BTCLI}" call AdminUtils.sudo_set_max_allowed_validators --args "{\"netuid\": ${NETUID}, \"max_allowed_validators\": 2}" --sudo -w alice -y >/dev/null
"${BTCLI}" call AdminUtils.sudo_set_weights_set_rate_limit --args "{\"netuid\": ${NETUID}, \"weights_set_rate_limit\": 5}" --sudo -w alice -y >/dev/null
"${BTCLI}" call AdminUtils.sudo_set_serving_rate_limit --args "{\"netuid\": ${NETUID}, \"serving_rate_limit\": 1}" --sudo -w alice -y >/dev/null
"${BTCLI}" call AdminUtils.sudo_set_tempo --args "{\"netuid\": ${NETUID}, \"tempo\": 10}" --sudo -w alice -y >/dev/null

step "7/7 质押 ${STAKE_TAO} TAO 取得验证许可"
"${BTCLI}" tx add-stake --netuid "${NETUID}" --amount-tao "${STAKE_TAO}" --rate-tolerance 0.2 -w ts_validator -H default -y
"${BTCLI}" wallet registrations -w ts_validator
echo
echo "✅ 完成。netuid=${NETUID} 已写入 .localnet/netuid"
echo "   下一步：bash scripts/run_demo.sh"