"""
Shared QA harness for the split Lawmatics MCP servers.

Mechanically enumerates *every* registered tool across all 4 servers and derives
each tool's expected (HTTP method, resolved path) from the generator's own domain
tables (generate_split_servers.py) — so the contract tests are pinned to the
source of truth, and coverage cannot silently miss a tool.

Not a test module itself. Imported by tests/test_*.py and by shard fixtures.

Key helpers:
  iter_tools()            -> list[ToolRec] for all servers (guaranteed complete)
  build_params(rec)       -> a *valid* input-model instance (deterministic dummies)
  RecordingClient / fake_ctx / run()
  expected route + kind live on each ToolRec

Every generated handler funnels through _api(ctx).<verb>(path, ...). The harness
injects a RecordingClient so a handler test asserts the handler actually reached
the HTTP layer (len(calls)==1 — the only defense, since handle_error() swallows
every exception including an AttributeError from a missing ctx) and hit the right
method+path.
"""
import asyncio
import importlib.util
import os
import sys
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

os.environ.setdefault("LAWMATICS_ACCESS_TOKEN", "qa-harness")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SERVER_MODULES = [
    "lawmatics_core",
    "lawmatics_intake",
    "lawmatics_marketing",
    "lawmatics_billing",
]

# A single deterministic id used for every required *_id path/body field so that
# resolved paths are predictable.
DUMMY_ID = "id_test_1"


def run(coro):
    """Run a coroutine on a fresh event loop (tests stay synchronous)."""
    return asyncio.new_event_loop().run_until_complete(coro)


# --------------------------------------------------------------------------- #
# Module loading (each server module gets its own namespace, loaded once)
# --------------------------------------------------------------------------- #
_MODCACHE: dict[str, Any] = {}


def load_module(name: str):
    if name in _MODCACHE:
        return _MODCACHE[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    _MODCACHE[name] = module
    return module


# --------------------------------------------------------------------------- #
# Expected routes, derived from the generator source (source of truth)
# --------------------------------------------------------------------------- #
def _build_route_table():
    import generate_split_servers as gen  # noqa: WPS433 (deliberate: source of truth)

    routes: dict[str, tuple[str, str, str, Optional[str]]] = {}
    # value = (method, resolved_path, kind, id_field_for_delete)
    for d in gen.CRUD_DOMAINS:
        pfx, path, id_field, noun, filters, cfields, ufields = d
        routes[f"lawmatics_list_{pfx}s"] = ("GET", path, "list", None)
        routes[f"lawmatics_get_{pfx}"] = ("GET", f"{path}/{DUMMY_ID}", "get", None)
        routes[f"lawmatics_create_{pfx}"] = ("POST", path, "create", None)
        routes[f"lawmatics_update_{pfx}"] = ("PUT", f"{path}/{DUMMY_ID}", "update", None)
        routes[f"lawmatics_delete_{pfx}"] = ("DELETE", f"{path}/{DUMMY_ID}", "delete", id_field)
    for d in gen.READ_ONLY_LIST:
        pfx, path, id_field, noun, filters = d
        routes[f"lawmatics_list_{pfx}s"] = ("GET", path, "list", None)
        routes[f"lawmatics_get_{pfx}"] = ("GET", f"{path}/{DUMMY_ID}", "get", None)

    # Hand-written special tools (explicit — mirror the SPECIAL_* blocks)
    routes["lawmatics_get_me"] = ("GET", "/users/me", "special", None)
    routes["lawmatics_find_contact"] = ("GET", "/contacts/find_by_email", "special", None)
    routes["lawmatics_find_company"] = ("GET", "/companies/find_by_email", "special", None)
    routes["lawmatics_find_matter"] = ("GET", "/matters/find_by_email", "special", None)
    routes["lawmatics_attach_tag"] = ("POST", f"/tags/{DUMMY_ID}/attach", "special", None)
    routes["lawmatics_detach_tag"] = ("POST", f"/tags/{DUMMY_ID}/detach", "special", None)
    routes["lawmatics_submit_form"] = ("POST", f"/forms/{DUMMY_ID}/submit", "special", None)
    routes["lawmatics_get_email_campaign_stats"] = (
        "GET", f"/email_campaigns/{DUMMY_ID}/stats", "special", None)
    routes["lawmatics_download_file"] = ("GET", f"/files/{DUMMY_ID}/download", "special", None)
    routes["lawmatics_create_transaction"] = ("POST", "/transactions", "special", None)
    # raw_request: user-supplied method/path; our builder pins these dummies.
    routes["lawmatics_raw_request"] = ("GET", "/ping", "raw", None)
    return routes


ROUTES = _build_route_table()


@dataclass
class ToolRec:
    server: str
    name: str
    fn: Callable
    model: type
    schema: dict
    annotations: dict
    description: str
    method: str
    path: str
    kind: str
    id_field: Optional[str] = None


def iter_tools() -> list[ToolRec]:
    """Every registered tool across all 4 servers, with derived routes."""
    recs: list[ToolRec] = []
    for mod_name in SERVER_MODULES:
        module = load_module(mod_name)
        tools = run(module.mcp.list_tools())
        tm = module.mcp._tool_manager
        for t in tools:
            managed = tm._tools[t.name]
            fn = managed.fn
            model = fn.__annotations__.get("params")
            if t.name not in ROUTES:
                raise AssertionError(
                    f"UNMAPPED TOOL {t.name} in {mod_name} — route table is stale "
                    f"(coverage gap). Add it to _build_route_table().")
            method, path, kind, id_field = ROUTES[t.name]
            recs.append(ToolRec(
                server=mod_name,
                name=t.name,
                fn=fn,
                model=model,
                schema=t.inputSchema,
                annotations=dict(managed.annotations) if managed.annotations else {},
                description=t.description or "",
                method=method,
                path=path,
                kind=kind,
                id_field=id_field,
            ))
    return recs


# --------------------------------------------------------------------------- #
# Deterministic valid-parameter builder (driven off the pydantic model)
# --------------------------------------------------------------------------- #
_NAME_OVERRIDES = {
    "find_by": "email",   # finders accept 'name'|'email'|'phone'
    "method": "GET",      # raw_request
    "path": "/ping",      # raw_request
}


def _dummy_for(name: str, annotation: Any) -> Any:
    if name in _NAME_OVERRIDES:
        return _NAME_OVERRIDES[name]
    origin = typing.get_origin(annotation)
    # strip Optional/Union[..., None]
    if origin is typing.Union:
        args = [a for a in typing.get_args(annotation) if a is not type(None)]
        if args:
            annotation = args[0]
            origin = typing.get_origin(annotation)
    if origin in (list, typing.List):
        return ["x"]
    if origin in (dict, typing.Dict):
        return {"k": "v"}
    if annotation is bool:
        return True
    if annotation is int:
        return 1
    if annotation is float:
        return 1.0
    if annotation is str or annotation is None:
        if name.endswith("_id") or name == "id":
            return DUMMY_ID
        return "test-value"
    # fallback for any exotic type
    return DUMMY_ID


def build_kwargs(rec: ToolRec) -> dict:
    """The minimal valid kwargs (required fields only) for rec.model."""
    kwargs = {}
    for fname, finfo in rec.model.model_fields.items():
        if finfo.is_required():
            kwargs[fname] = _dummy_for(fname, finfo.annotation)
    return kwargs


def build_params(rec: ToolRec):
    """Construct a *valid* instance of rec.model filling only required fields."""
    return rec.model(**build_kwargs(rec))


def has_required(rec: ToolRec) -> bool:
    return any(f.is_required() for f in rec.model.model_fields.values())


# --------------------------------------------------------------------------- #
# Recording HTTP client + fake MCP context
# --------------------------------------------------------------------------- #
class RecordingClient:
    """Stands in for LawmaticsClient. Records every call; returns a fixture."""

    def __init__(self, response: Any):
        self.response = response
        self.calls: list[tuple[str, str, dict]] = []

    async def request(self, method, path, **kw):
        self.calls.append((method, path, kw))
        return self.response

    async def get(self, p, **kw):
        return await self.request("GET", p, **kw)

    async def post(self, p, **kw):
        return await self.request("POST", p, **kw)

    async def put(self, p, **kw):
        return await self.request("PUT", p, **kw)

    async def delete(self, p, **kw):
        return await self.request("DELETE", p, **kw)

    async def close(self):
        pass


class _FakeReqCtx:
    def __init__(self, api):
        self.lifespan_context = {"api": api}


class FakeCtx:
    """Mimics the FastMCP Context enough for _api(ctx) to resolve the client."""

    def __init__(self, api):
        self.request_context = _FakeReqCtx(api)


def fake_ctx(response: Any):
    client = RecordingClient(response)
    return client, FakeCtx(client)


DEFAULT_FIXTURE = {"data": {"id": DUMMY_ID, "attributes": {"probe": True}}, "_synthetic": True}


def invoke(rec: ToolRec, response: Any = None, params=None):
    """Invoke a tool handler with a recording client. Returns (result, client)."""
    if response is None:
        response = DEFAULT_FIXTURE
    if params is None:
        params = build_params(rec)
    client, ctx = fake_ctx(response)
    result = run(rec.fn(params, ctx))
    return result, client
