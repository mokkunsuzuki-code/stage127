# qsp_core/qsp_108_protocol.py
"""
Stage108 style: AES-GCM encrypt/decrypt

Wire format:
  data = iv(12) + ciphertext(N) + tag(16)

MIT License
Copyright (c) 2025 Motohiro Suzuki
"""

from __future__ import annotations

from dataclasses import dataclass
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os


@dataclass(frozen=True)
class QSP108Ciphertext:
    iv: bytes
    ciphertext: bytes
    tag: bytes


def qsp108_encrypt(plaintext: bytes, key: bytes) -> QSP108Ciphertext:
    if len(key) not in (16, 24, 32):
        raise ValueError("AESGCM key must be 16/24/32 bytes")
    iv = os.urandom(12)
    aes = AESGCM(key)
    ct_and_tag = aes.encrypt(iv, plaintext, associated_data=None)
    # cryptography AESGCM returns ciphertext||tag
    ciphertext = ct_and_tag[:-16]
    tag = ct_and_tag[-16:]
    return QSP108Ciphertext(iv=iv, ciphertext=ciphertext, tag=tag)


def qsp108_decrypt(data: bytes, key: bytes) -> bytes:
    if len(key) not in (16, 24, 32):
        raise ValueError("AESGCM key must be 16/24/32 bytes")
    if len(data) < 12 + 16:
        raise ValueError("cipher data too short")

    iv = data[:12]
    ct_and_tag = data[12:]  # ciphertext||tag
    aes = AESGCM(key)
    return aes.decrypt(iv, ct_and_tag, associated_data=None)
