"""End-to-end stdio MCP handshake: start each server as a subprocess, initialize,
list tools, and count. Confirms the handshake count matches the inventory. No network.

Run from the repository root: python tools/handshake_capture.py
"""
import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]  # repository root
EXPECTED = {
    "lawmatics_core": 113,
    "lawmatics_intake": 25,
    "lawmatics_marketing": 10,
    "lawmatics_billing": 27,
}


async def handshake(mod):
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / f"{mod}.py")],
        env={**os.environ, "LAWMATICS_ACCESS_TOKEN": "handshake"},
    )
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            result = await s.list_tools()
            return [t.name for t in result.tools]


def main():
    total = 0
    ok = True
    print("stdio MCP handshake — tools/list per server")
    print("=" * 52)
    for mod, exp in EXPECTED.items():
        names = asyncio.new_event_loop().run_until_complete(handshake(mod))
        n = len(names)
        total += n
        dup = len(names) != len(set(names))
        status = "OK" if n == exp else "MISMATCH"
        if n != exp:
            ok = False
        print(f"{status:9} {mod:22} {n:3} tools (expected {exp}){'  [dup names!]' if dup else ''}")
    print("=" * 52)
    print(f"TOTAL registrations across 4 servers: {total} (expected 175)")
    print(f"raw_request registered per-server x4 -> distinct names = {total - 3} (172)")
    if not ok or total != 175:
        raise SystemExit(1)
    print("Handshake: PASS, count matches inventory.")


if __name__ == "__main__":
    main()
