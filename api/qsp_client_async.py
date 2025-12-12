# api/qsp_client_async.py
"""
Stage127: QSP Async Client (ACK/NACK + retransmit)

MIT License
Copyright (c) 2025 Motohiro Suzuki
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from dataclasses import dataclass
from typing import Optional, Dict, Tuple

from transport.message_frame import (
    QSPFrameType,
    QSPFrameHeader,
    encode_frame,
    decode_frame,
)
from qsp_core.qsp_108_protocol import qsp108_encrypt
from qsp_core.key_source import DeterministicKeyDeriver


def _now() -> float:
    return time.time()


@dataclass
class RetransmitConfig:
    ack_timeout_sec: float = 0.25  # RTO
    max_retry: int = 5


@dataclass
class SentFrame:
    header: QSPFrameHeader
    payload: bytes
    last_send_at: float
    retry: int


class QSPClientAsync:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 9027,
        version: int = 1,
        seed: bytes = b"QSP_STAGE127_SHARED_SEED__CHANGE_ME",
        key_len: int = 32,
        cfg: Optional[RetransmitConfig] = None,
    ) -> None:
        self.host = host
        self.port = port
        self.version = version

        self._keyderiver = DeterministicKeyDeriver(seed=seed, key_len=key_len)
        self._cfg = cfg or RetransmitConfig()

        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None

        self._seq_counters: Dict[int, int] = {}  # per stream
        self._inflight: Dict[Tuple[int, int], SentFrame] = {}  # (stream_id, seq) -> sent frame

        self._rx_task: Optional[asyncio.Task] = None
        self._rtx_task: Optional[asyncio.Task] = None

    def _next_seq(self, stream_id: int) -> int:
        current = self._seq_counters.get(stream_id, 0)
        self._seq_counters[stream_id] = current + 1
        return current

    async def connect(self, client_id: Optional[str] = None) -> None:
        self.reader, self.writer = await asyncio.open_connection(self.host, self.port)

        if client_id is None:
            client_id = str(uuid.uuid4())

        # start background loops
        self._rx_task = asyncio.create_task(self._rx_loop())
        self._rtx_task = asyncio.create_task(self._retransmit_loop())

        # send handshake (stream=0)
        handshake_seq = self._next_seq(0)
        handshake = {
            "client_id": client_id,
            "protocol": "QSP-127",
            "timestamp": _now(),
            "features": {
                "ack": True,
                "nack": True,
                "ack_timeout_sec": self._cfg.ack_timeout_sec,
                "max_retry": self._cfg.max_retry,
            },
        }
        payload = json.dumps(handshake).encode("utf-8")
        hdr = QSPFrameHeader(
            version=self.version,
            frame_type=QSPFrameType.HANDSHAKE,
            stream_id=0,
            seq=handshake_seq,
            payload_len=len(payload),
        )
        await self._send_and_track(hdr, payload)
        print("[ST127][CLIENT][INFO] Handshake sent:", handshake)

    async def _send_and_track(self, header: QSPFrameHeader, payload: bytes) -> None:
        if self.writer is None:
            raise RuntimeError("not connected")

        frame_bytes = encode_frame(header, payload)
        self.writer.write(frame_bytes)
        await self.writer.drain()

        key = (header.stream_id, header.seq)
        self._inflight[key] = SentFrame(
            header=header,
            payload=payload,
            last_send_at=_now(),
            retry=0,
        )

    async def _resend(self, sent: SentFrame) -> None:
        if self.writer is None:
            return
        frame_bytes = encode_frame(sent.header, sent.payload)
        self.writer.write(frame_bytes)
        await self.writer.drain()
        sent.last_send_at = _now()
        sent.retry += 1

    async def _rx_loop(self) -> None:
        assert self.reader is not None
        try:
            while True:
                header, payload = await decode_frame(self.reader)

                if header.frame_type in (QSPFrameType.ACK, QSPFrameType.NACK):
                    try:
                        msg = json.loads(payload.decode("utf-8"))
                    except Exception:
                        msg = {"raw": payload.decode("utf-8", errors="replace")}

                    key = (header.stream_id, header.seq)

                    if header.frame_type == QSPFrameType.ACK:
                        if key in self._inflight:
                            del self._inflight[key]
                        # optional log
                        # print(f"[ST127][CLIENT][INFO] ACK sid={header.stream_id} seq={header.seq}")
                    else:
                        # NACK -> keep inflight, retransmit loop will resend
                        print(f"[ST127][CLIENT][WARN] NACK sid={header.stream_id} seq={header.seq} msg={msg}")

                else:
                    # client doesn't expect MSG/FILE from server in this minimal Stage127
                    pass

        except asyncio.IncompleteReadError:
            pass
        except Exception as e:
            print(f"[ST127][CLIENT][ERROR] rx_loop exception: {e}")

    async def _retransmit_loop(self) -> None:
        while True:
            await asyncio.sleep(0.05)

            if not self._inflight:
                continue

            now = _now()
            # iterate copy to allow delete
            for key, sent in list(self._inflight.items()):
                # timeout?
                if now - sent.last_send_at < self._cfg.ack_timeout_sec:
                    continue

                if sent.retry >= self._cfg.max_retry:
                    print(f"[ST127][CLIENT][ERROR] Give up sid={sent.header.stream_id}, seq={sent.header.seq} (max_retry reached)")
                    del self._inflight[key]
                    continue

                print(f"[ST127][CLIENT][WARN] Retransmit sid={sent.header.stream_id}, seq={sent.header.seq}, retry={sent.retry+1}")
                await self._resend(sent)

    async def send_text(self, message: str, stream_id: int = 1) -> None:
        if self.writer is None:
            raise RuntimeError("not connected")

        seq = self._next_seq(stream_id)
        key = self._keyderiver.key_for(stream_id, seq)

        cipher = qsp108_encrypt(message.encode("utf-8"), key)
        payload = cipher.iv + cipher.ciphertext + cipher.tag

        hdr = QSPFrameHeader(
            version=self.version,
            frame_type=QSPFrameType.MSG,
            stream_id=stream_id,
            seq=seq,
            payload_len=len(payload),
        )
        await self._send_and_track(hdr, payload)
        print(f"[ST127][CLIENT][INFO] TEXT sent sid={stream_id}, seq={seq}, bytes={len(payload)}")

    async def close(self) -> None:
        # allow time for ACKs
        await asyncio.sleep(0.05)

        if self._rx_task:
            self._rx_task.cancel()
        if self._rtx_task:
            self._rtx_task.cancel()

        if self.writer is not None:
            try:
                self.writer.close()
                await self.writer.wait_closed()
            except Exception:
                pass

        self.writer = None
        self.reader = None
        print("[ST127][CLIENT][INFO] Connection closed")
