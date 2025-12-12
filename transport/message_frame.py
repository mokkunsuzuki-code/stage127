# transport/message_frame.py
"""
Stage127: QSP Frame Definitions (with ACK/NACK)

MIT License © 2025 Motohiro Suzuki
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import Tuple


class QSPFrameType(IntEnum):
    HANDSHAKE = 1
    TEXT = 2
    FILE = 3
    ACK = 0xA1
    NACK = 0xA2
    ERROR = 0xEE
    CLOSE = 0xFF

    # 後方互換用
    MSG = TEXT


@dataclass
class QSPFrameHeader:
    version: int
    frame_type: QSPFrameType
    stream_id: int
    seq: int
    payload_len: int


_HEADER_STRUCT = struct.Struct("!BBBBI")  # v, type, sid, seq, len


def encode_frame(header: QSPFrameHeader, payload: bytes) -> bytes:
    """ヘッダ＋ペイロードを 1 フレームにまとめる"""

    if len(payload) != header.payload_len:
        raise ValueError(
            f"payload_len mismatch: header={header.payload_len}, actual={len(payload)}"
        )

    header_bytes = _HEADER_STRUCT.pack(
        header.version,
        int(header.frame_type),
        header.stream_id,
        header.seq,
        header.payload_len,
    )
    return header_bytes + payload


async def decode_frame(reader) -> Tuple[QSPFrameHeader, bytes]:
    """
    StreamReader から 1 フレーム分読み取ってデコードする（非同期）。
    """

    async def _read_exact(n: int) -> bytes:
        data = await reader.readexactly(n)
        if len(data) != n:
            raise EOFError(f"expected {n} bytes, got {len(data)}")
        return data

    header_bytes = await _read_exact(_HEADER_STRUCT.size)
    version, frame_type_raw, stream_id, seq, payload_len = _HEADER_STRUCT.unpack(
        header_bytes
    )

    try:
        frame_type = QSPFrameType(frame_type_raw)
    except ValueError:
        raise ValueError(f"Unknown frame type: {frame_type_raw}")

    header = QSPFrameHeader(
        version=version,
        frame_type=frame_type,
        stream_id=stream_id,
        seq=seq,
        payload_len=payload_len,
    )

    payload = await _read_exact(payload_len)
    return header, payload
