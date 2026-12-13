"""链上工具（bittensor SDK v11）：钱包、元图、局域网 IP。

v11 要点：读数据用 client.subnets.metagraph(netuid)，交易用 client.execute(bt.X(...), wallet)；
元图节点是记录（n.uid / n.hotkey / n.axon / n.validator_permit / n.alpha_stake）。
"""

from __future__ import annotations

import ipaddress
import os
import socket
from pathlib import Path
from typing import Optional

SUBNET_DIR = Path(__file__).resolve().parents[1]
LOCALNET_DIR = SUBNET_DIR / ".localnet"


def _patch_http_auth_compat() -> None:
    """兼容 11.3.0 与 11.3.2+：新版 verify 要求 expected_crypto_type 时默认补 sr25519。"""
    try:
        import inspect

        import bittensor as bt

        orig = getattr(bt.http_auth, "verify", None)
        if orig is None or getattr(orig, "_ts_patched", False):
            return
        if "expected_crypto_type" in inspect.signature(orig).parameters:

            def _compat(*args, **kwargs):
                kwargs.setdefault("expected_crypto_type", 1)
                return orig(*args, **kwargs)

            _compat._ts_patched = True
            bt.http_auth.verify = _compat
    except Exception:
        pass


_patch_http_auth_compat()


def default_wallet_path() -> str:
    return os.getenv("BT_WALLET_PATH") or str(LOCALNET_DIR / "wallets")


def default_network() -> str:
    return os.getenv("BT_NETWORK", "local")


def default_netuid() -> int:
    if os.getenv("TS_NETUID"):
        return int(os.environ["TS_NETUID"])
    f = LOCALNET_DIR / "netuid"
    return int(f.read_text().strip()) if f.exists() else 2


def load_wallet(name: str, hotkey: str = "default", path: Optional[str] = None):
    from bittensor.wallet import Wallet

    return Wallet(name=name, hotkey=hotkey, path=path or default_wallet_path())


def hotkey_ss58(wallet) -> str:
    return wallet.hotkey.ss58_address


def lan_ip() -> str:
    """链上拒绝 127.0.0.1（InvalidIpAddress），发布端点要用局域网/公网 IP。"""
    if os.getenv("TS_EXTERNAL_IP"):
        return os.environ["TS_EXTERNAL_IP"]
    candidates = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        candidates.append(s.getsockname()[0])
    except OSError:
        pass
    finally:
        s.close()
    fake = ipaddress.ip_network("198.18.0.0/15")
    usable = []
    for c in dict.fromkeys(candidates):
        ip = ipaddress.ip_address(c)
        if not ip.is_loopback and ip.is_private and ip not in fake:
            usable.append(c)
    return sorted(usable, key=lambda c: (not c.startswith("192.168."), c))[0] if usable else "127.0.0.1"


def fetch_metagraph(network: str, netuid: int):
    import bittensor as bt

    return bt.Subtensor(network).subnets.metagraph(netuid)