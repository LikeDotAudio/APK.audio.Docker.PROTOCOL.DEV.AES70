# Part of the APK.audio project — http://APK.audio — made by Anthony Kuzub
# MIT Licence. Free, for everyone, for ever. Full text in LICENSE at the root.
# ==========================================
# Header: aes70_tester.py
# Purpose: aes70_tester.py implementation.
# Description: Logic and implementation for aes70_tester.py implementation.
# 
# Version: 26.07.05.1
# Change Log:
# - 2026-07-05: Initial annotation and documentation added.
# ==========================================

#!/usr/bin/env python3
"""Real AES70 (OCA / OCP.1 over TCP) tester: connect + sniff wire bytes.
    P="APK:Documentation/230_📐📡🤝 Standards and Protocols/Protocols"
    python3 "$P/aes70/aes70_tester.py" [--host H] [--port N] [--timeout S]
"""
import pathlib, struct, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import argparse
from _proto_util import config, tcp_probe  # noqa: E402

# OCP.1 GetModelDescription command PDU to DeviceManager (object 1, method 3.6)
_CMD = (
    struct.pack("!I", 17)
    + struct.pack("!I", 1)
    + struct.pack("!I", 1)
    + struct.pack("!H", 3)
    + struct.pack("!H", 6)
    + struct.pack("!B", 0)
)
_PDU_SIZE = 9 + len(_CMD)
OCP1_GET_MODEL_DESCRIPTION = (
    struct.pack("!B", 0x3B)
    + struct.pack("!H", 1)
    + struct.pack("!I", _PDU_SIZE)
    + struct.pack("!B", 1)
    + struct.pack("!H", 1)
    + _CMD
)

if __name__ == "__main__":
    cfg, _ = config("aes70")
    ap = argparse.ArgumentParser(prog="aes70_tester")
    ap.add_argument("--host", default=cfg.get("host", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(cfg.get("port", 50014)))
    ap.add_argument("--timeout", type=float, default=5.0)
    a = ap.parse_args()
    # OCP.1 is binary; send GetModelDescription request and verify response.
    sys.exit(tcp_probe(a.host, a.port, OCP1_GET_MODEL_DESCRIPTION, a.timeout, label="AES70/OCP.1"))
