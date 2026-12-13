# TradeScope SEA 子网（本地测试链实现）

东南亚跨境贸易风险情报网络的 Bittensor 子网脚手架：矿工提交标准化 **Risk Map Packet**，
验证者用**确定性规则**回查证据并按 11 个子项评分，把边际贡献汇总为 UID 权重提交上链。

对齐 **bittensor SDK / btcli 11.x**：无 Axon/Dendrite/Synapse，节点间为普通 HTTP +
`bt.http_auth` hotkey 签名；链上只保存矿工 `ip:port`；权重用 `client.execute(bt.SetWeights(...), wallet)`。

## 目录

```
subnet/
├── tradescope/          # 共享逻辑（不依赖 bittensor 的部分可离线单测）
│   ├── protocol.py      #   HTTP 契约与 11 个提交字段
│   ├── corpus.py        #   教学语料：模拟原件 + 任务（越南洪水案例）
│   ├── packet.py        #   结构校验、引文回查、来源指纹、去重指纹
│   ├── scoring.py       #   准入闸门 + 35/45/20 共 11 子项 + 边际增量
│   ├── strategies.py    #   6 种教学矿工策略（诚实/只发现/越界推断/伪造/重复）
│   └── chain.py         #   v11 钱包 / 元图 / 局域网 IP 工具
├── miner/miner.py       # 矿工进程：签名校验 + 验证者白名单 + /packet 服务
├── validator/validator.py  # 验证者进程：评分、入库、EMA、SetWeights
├── scripts/             # 环境、本地链、子网初始化、端到端演示
├── tests/test_scoring.py   # 离线单测（python3 -m unittest discover -s tests）
└── docs/                # 测试链手册 / 矿工文档 / 验证者文档 / 评分规则
```

## 快速开始

前提：容器运行时（Docker Desktop / OrbStack / Colima 任一）+ Python 3.10–3.14（推荐 uv）。

```bash
cd subnet
bash scripts/setup_env.sh        # 建 .venv 并安装 bittensor 11.x
source .venv/bin/activate
bash scripts/start_localnet.sh   # 本地教学链 ws://127.0.0.1:9944（12 秒出块）
bash scripts/setup_localnet.sh   # 钱包、子网、注册、质押（netuid 写入 .localnet/netuid）
bash scripts/run_demo.sh         # 6 矿工 + 验证者 2 轮 + 提交并读回权重
```

只跑评分逻辑、不碰链：

```bash
python3 -m unittest discover -s tests
```

## 一轮演示会发生什么

验证者向 6 个矿工发同一道题（越南洪水是否影响园区经甲港出口），按子项实算：

| 策略 | 行为 | 本轮得分 | 准入 |
|---|---|---:|---|
| full | 补全实体、三段传导、适用条件与反证 | 93.54 | 通过 |
| route | 定位到港线路，缺港口运行证据 | 72.71 | 通过 |
| road | 确认封路，但夹带一段无依据推断 | 56.38 | 通过 |
| discover | 只报告洪水，不建贸易关联 | 0 | 缺乏有效贸易关联 |
| overreach | 由封路推断停港 | 0 | 缺乏有效贸易关联 |
| forger | 伪造港口公告 | 0 | 伪造证据 |

第二轮重复提交同一份数据包会被指纹去重判为「完全重复」，准入 0；
后入库的相同事实/关联不再计增量分（边际贡献、非赢家通吃）。

## 文档

- [docs/01_测试链操作手册.md](docs/01_测试链操作手册.md) — 环境、注册、质押、权重、排错
- [docs/02_矿工文档.md](docs/02_矿工文档.md) — 职责、11 字段、接口、运营与替换真实管线
- [docs/03_验证者文档.md](docs/03_验证者文档.md) — 核验流水线、状态库、EMA 与权重提交
- [docs/04_评分与准入规则.md](docs/04_评分与准入规则.md) — 子项公式、准入、边际增量算例

网页版项目说明见仓库根目录 `index.html` 与 <https://jiezi77706.github.io/TradeScope/>。