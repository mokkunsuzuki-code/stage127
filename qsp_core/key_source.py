# qsp_core/key_source.py
"""
Deterministic "QKD-like" key derivation for Stage127.

Key = HMAC-SHA256(seed, f"{stream_id}:{seq}")[:key_len]

MIT License
Copyright (c) 2025 Motohiro Suzuki
"""

from __future__ import annotations

import hmac
import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class DeterministicKeyDeriver:
    seed: bytes
    key_len: int = 32

    def key_for(self, stream_id: int, seq: int) -> bytes:
        msg = f"{stream_id}:{seq}".encode("utf-8")
        digest = hmac.new(self.seed, msg, hashlib.sha256).digest()
        return digest[: self.key_len]
