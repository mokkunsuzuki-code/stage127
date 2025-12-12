# api/qsp_server_async.py
"""
Stage127: QSP Async Server (ACK/NACK + retransmit-friendly)

MIT License
Copyright (c) 2025 Motohiro Suzuki
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from enum import IntEnum
from typing import Optional, Dict, Tuple

from transport.message_frame import (
    QSPFrameType,
    QSPFrameHeader,
    encode_frame,
    decode_frame,
)
from qsp_core.qsp_108_protocol import qsp108_decrypt
from qsp_core.key_source import DeterministicKeyDeriver


class NackReason(IntEnum):
    DECRYPT_FAIL = 1
    INVALID_FRAME = 2
    UNSUPPORTED = 3


def _ts() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())


@dataclass
class ServerConfig:
    host: str = "127.0.0.1"
    port: int = 9027
    version: int = 1
    seed: bytes = b"QSP_STAGE127_SHARED_SEED__CHANGE_ME"
    key_len: int = 32


class QSPServerAsync:
    def __init__(self, host: str = "127.0.0.1", port: int = 9027) -> None:
        self.cfg = ServerConfig(host=host, port=port)
        self._server: Optional[asyncio.base_events.Server] = None
        self._keyderiver = DeterministicKeyDeriver(seed=self.cfg.seed, key_len=self.cfg.key_len)

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle_client, self.cfg.host, self.cfg.port)
        print(f"[ST127][SERVER][INFO] Stage127 server started on ({self.cfg.host}, {self.cfg.port})")
        async with self._server:
            await self._server.serve_forever()

    async def _send_ack(self, writer: asyncio.StreamWriter, stream_id: int, seq: int) -> None:
        payload = json.dumps({"ack": True, "seq": seq}).encode("utf-8")
        hdr = QSPFrameHeader(
            version=self.cfg.version,
            frame_type=QSPFrameType.ACK,
            stream_id=stream_id,
            seq=seq,
            payload_len=len(payload),
        )
        writer.write(encode_frame(hdr, payload))
        await writer.drain()

    async def _send_nack(self, writer: asyncio.StreamWriter, stream_id: int, seq: int, reason: NackReason, detail: str) -> None:
        payload = json.dumps({"ack": False, "seq": seq, "reason": int(reason), "detail": detail}).encode("utf-8")
        hdr = QSPFrameHeader(
            version=self.cfg.version,
            frame_type=QSPFrameType.NACK,
            stream_id=stream_id,
            seq=seq,
            payload_len=len(payload),
        )
        writer.write(encode_frame(hdr, payload))
        await writer.drain()

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        print(f"[ST127][SERVER][INFO] Client connected from {peer}")

        try:
            while True:
                header, payload = await decode_frame(reader)

                if header.version != self.cfg.version:
                    await self._send_nack(writer, header.stream_id, header.seq, NackReason.INVALID_FRAME, "bad version")
                    continue

                if header.frame_type == QSPFrameType.HANDSHAKE:
                    try:
                        hs = json.loads(payload.decode("utf-8"))
                    except Exception as e:
                        await self._send_nack(writer, header.stream_id, header.seq, NackReason.INVALID_FRAME, f"handshake json error: {e}")
                        continue
                    print(f"[ST127][SERVER][INFO] Handshake received: {hs}")
                    # (Handshake itself ACK)
                    await self._send_ack(writer, header.stream_id, header.seq)

                elif header.frame_type in (QSPFrameType.MSG, QSPFrameType.FILE):
                    # Deterministic key based on (stream_id, seq)
                    key = self._keyderiver.key_for(header.stream_id, header.seq)
                    try:
                        plaintext = qsp108_decrypt(payload, key)
                    except Exception as e:
                        print(f"[ST127][SERVER][ERROR] Decrypt fail sid={header.stream_id}, seq={header.seq}: {e}")
                        await self._send_nack(writer, header.stream_id, header.seq, NackReason.DECRYPT_FAIL, str(e))
                        continue

                    if header.frame_type == QSPFrameType.MSG:
                        try:
                            text = plaintext.decode("utf-8", errors="replace")
                        except Exception:
                            text = repr(plaintext)
                        print(f"[ST127][SERVER][INFO] TEXT decrypted sid={header.stream_id}, seq={header.seq}: {text}")
                    else:
                        print(f"[ST127][SERVER][INFO] FILE decrypted sid={header.stream_id}, seq={header.seq}: {len(plaintext)} bytes")

                    await self._send_ack(writer, header.stream_id, header.seq)

                elif header.frame_type in (QSPFrameType.ACK, QSPFrameType.NACK):
                    # server doesn't expect ACK/NACK from client in this minimal Stage127
                    pass
                else:
                    await self._send_nack(writer, header.stream_id, header.seq, NackReason.UNSUPPORTED, f"unsupported frame_type={int(header.frame_type)}")

        except asyncio.IncompleteReadError:
            print(f"[ST127][SERVER][INFO] Client disconnected: {peer}")
        except Exception as e:
            print(f"[ST127][SERVER][ERROR] Exception: {e}")
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
            print(f"[ST127][SERVER][INFO] Session closed: {peer}")
