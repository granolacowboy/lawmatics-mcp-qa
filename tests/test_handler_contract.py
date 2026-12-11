"""
Per-tool handler contract tests (one case per registered tool, all servers).

Each test invokes the real handler function with a RecordingClient injected via a
fake context, then asserts the handler actually reached the HTTP layer and hit
the route derived from the generator source. len(calls)==1 is the load-bearing
assertion: handle_error() swallows every exception, so a handler that never
reached HTTP (or blew up early) would otherwise look like a pass.
"""
import json

import pytest

import qa_harness as H

RECS = H.iter_tools()
IDS = [f"{r.server.split('_')[-1]}:{r.name}" for r in RECS]


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_handler_reaches_http_exactly_once(rec):
    _result, client = H.invoke(rec)
    assert len(client.calls) == 1, (
        f"{rec.name}: recorded {len(client.calls)} HTTP calls (expected exactly 1). "
        f"0 means the handler errored before the API call (e.g. ctx not injected)."
    )


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_handler_uses_expected_method_and_path(rec):
    _result, client = H.invoke(rec)
    method, path, _kw = client.calls[0]
    assert (method, path) == (rec.method, rec.path), (
        f"{rec.name}: handler issued {method} {path}, "
        f"generator source implies {rec.method} {rec.path}"
    )


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_handler_return_shape(rec):
    result, _client = H.invoke(rec)
    parsed = json.loads(result)  # every handler defaults to JSON formatting
    if rec.kind == "delete":
        assert parsed == {"deleted": True, rec.id_field: H.DUMMY_ID}, (
            f"{rec.name}: delete did not return the confirmation shape"
        )
    else:
        assert parsed == H.DEFAULT_FIXTURE, (
            f"{rec.name}: handler did not round-trip the API response"
        )


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_list_handler_sends_pagination(rec):
    if rec.kind != "list":
        pytest.skip("pagination only applies to list tools")
    _result, client = H.invoke(rec)
    _method, _path, kw = client.calls[0]
    params = kw.get("params", {})
    assert "limit" in params and "offset" in params, (
        f"{rec.name}: list tool did not forward limit/offset pagination"
    )
    assert params["limit"] <= 100, f"{rec.name}: limit not clamped to MAX_LIMIT"
