# run_fuzz127.py
"""
Stage127 fuzz 実行スクリプト

MIT License
Copyright (c) 2025 Motohiro Suzuki
"""

import asyncio
from diagnostics.fuzz_tester import send_random_garbage


async def main() -> None:
    await send_random_garbage(host="127.0.0.1", port=9027, rounds=20)


if __name__ == "__main__":
    asyncio.run(main())
