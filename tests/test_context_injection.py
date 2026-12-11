"""
CRITICAL regression test: FastMCP context injection.

Every generated handler resolves its API client via `_api(ctx)` ->
`ctx.request_context.lifespan_context["api"]`. FastMCP only injects the real
Context (and only excludes it from the exposed input schema) when the handler's
context parameter is annotated `ctx: Context`. If it is left untyped
(`ctx=None`), FastMCP treats it as an ordinary string parameter: the real
context is never injected, `_api(None)` raises AttributeError, and — because
`handle_error` swallows it — EVERY tools/call silently returns
`"Error: AttributeError: 'NoneType' ..."` with isError=False.

The list-only smoke test cannot see this; these assertions can. One case per
registered tool (all servers).
"""
import pytest

import qa_harness as H

RECS = H.iter_tools()
IDS = [f"{r.server.split('_')[-1]}:{r.name}" for r in RECS]


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_context_kwarg_recognized(rec):
    mod = H.load_module(rec.server)
    managed = mod.mcp._tool_manager._tools[rec.name]
    assert managed.context_kwarg == "ctx", (
        f"{rec.name}: context_kwarg={managed.context_kwarg!r} — FastMCP is not "
        f"injecting the context; every tools/call returns AttributeError at "
        f"runtime. Handler must declare `ctx: Context`."
    )


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_ctx_not_leaked_into_schema(rec):
    top_props = list(rec.schema.get("properties", {}).keys())
    assert top_props == ["params"], (
        f"{rec.name}: exposed input schema leaks non-params properties "
        f"{top_props} (ctx must be an injected Context, not a tool argument)."
    )
