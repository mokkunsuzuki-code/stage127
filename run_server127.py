# run_server127.py
"""
Stage127 サーバー起動スクリプト

MIT License © 2025 Motohiro Suzuki
"""

import asyncio

from api.qsp_server_async import QSPServerAsync


async def main() -> None:
    server = QSPServerAsync(
        host="127.0.0.1",
        port=9027,
    )
    await server.start()


if __name__ == "__main__":
    asyncio.run(main())
