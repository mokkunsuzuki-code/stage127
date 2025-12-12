# run_client127.py
"""
Stage127 クライアント起動スクリプト（単発 TEXT）

MIT License © 2025 Motohiro Suzuki
"""

import asyncio

from api.qsp_client_async import QSPClientAsync


async def main() -> None:
    client = QSPClientAsync(host="127.0.0.1", port=9027)
    await client.connect()
    await client.send_text("Hello from Stage127 client with reliable delivery!")
    # ACK を待つため少しスリープ
    await asyncio.sleep(1.0)
    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
