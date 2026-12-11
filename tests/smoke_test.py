"""
Smoke test for the split Lawmatics MCP servers.

Two checks per server:
  1. registration - the module imports and registers the expected tool count.
     Catches F-1 (`from __future__ import annotations` zeroed registration under
     pydantic >=2.11) and F-2 (unpinned mcp[cli] resolving to 2.x).
  2. handshake - the server actually starts over stdio and answers initialize +
     tools/list. Catches runtime API drift such as the lifespan(server) signature
     and the lifespan_context accessor, which registration alone does not exercise.

Run:  pytest -q tests/smoke_test.py
or:   python tests/smoke_test.py       (works without pytest installed)
"""
import asyncio
import importlib.util
import os
import sys
from pathlib import Path

try:
    import pytest
    _HAVE_PYTEST = True
except ImportError:
    _HAVE_PYTEST = False

os.environ.setdefault("LAWMATICS_ACCESS_TOKEN", "smoke-test")

ROOT = Path(__file__).resolve().parent.parent
EXPECTED = {
    "lawmatics_core": 113,
    "lawmatics_intake": 25,
    "lawmatics_marketing": 10,
    "lawmatics_billing": 27,
}


def _load(module_name):
    path = ROOT / f"{module_name}.py"
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _registered_count(module_name):
    module = _load(module_name)
    return len(asyncio.new_event_loop().run_until_complete(module.mcp.list_tools()))


async def _handshake_count(module_name):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / f"{module_name}.py")],
        env={**os.environ, "LAWMATICS_ACCESS_TOKEN": "smoke-test"},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()
            return len(result.tools)


def _check(module_name, expected):
    reg = _registered_count(module_name)
    assert reg == expected, f"{module_name}: registered {reg}, expected {expected}"
    try:
        import mcp.client.stdio  # noqa: F401  (verify the client API is importable)
    except Exception:
        return (reg, None)
    hs = asyncio.new_event_loop().run_until_complete(_handshake_count(module_name))
    assert hs == expected, f"{module_name}: handshake returned {hs}, expected {expected}"
    return (reg, hs)


if _HAVE_PYTEST:
    @pytest.mark.parametrize("module_name,expected", sorted(EXPECTED.items()))
    def test_server(module_name, expected):
        _check(module_name, expected)


if __name__ == "__main__":
    failures = 0
    for name, exp in sorted(EXPECTED.items()):
        try:
            reg, hs = _check(name, exp)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            failures += 1
            continue
        detail = "registration + handshake" if hs is not None else "registration only (mcp client unavailable)"
        print(f"OK {name}: {reg} tools ({detail})")
    raise SystemExit(1 if failures else 0)
