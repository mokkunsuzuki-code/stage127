# run_bench127_text.py
"""
Stage127 TEXT ベンチマークスクリプト（ACK付き）

MIT License © 2025 Motohiro Suzuki
"""

import asyncio
import time

from api.qsp_client_async import QSPClientAsync


async def main(rounds: int = 50) -> None:
    client = QSPClientAsync(host="127.0.0.1", port=9027)
    await client.connect()

    start = time.perf_counter()
    for i in range(rounds):
        msg = f"[Stage127 TEXT Benchmark] round={i}"
        await client.send_text(msg, stream_id=1)
    # ACK が返ってくるまで少し待つ
    await asyncio.sleep(2.0)
    end = time.perf_counter()

    await client.close()

    elapsed = end - start
    print(f"[ST127][BENCH] rounds={rounds}, elapsed={elapsed:.6f} sec")


if __name__ == "__main__":
    asyncio.run(main())
