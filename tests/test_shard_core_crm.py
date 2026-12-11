"""
Additive contract tests for the "core-crm" shard.

Entities: contact, company, matter, user, note, task, subtask, comment, interaction.

These are DESCRIPTION-AGNOSTIC (nothing asserts docstring/description text) and run
fully in-process against the current (fixed) generated servers via qa_harness's
RecordingClient -- no network, no live Lawmatics calls.

Coverage:
  (a) fmt() MARKDOWN branch on each list tool (previously untested).
  (b) MAX_LIMIT pagination clamp in pp() for each list tool, plus the schema-level
      le=MAX_LIMIT guard a real MCP client hits first.
  (c) required-field rejection for every create tool that has required fields, plus
      a meta-assertion pinning exactly which create tools accept an empty body.

Guard rails against false passes: generated handlers wrap everything in
try/except -> handle_error(), which returns a plain string on ANY failure. So each
handler test also asserts the handler actually reached the HTTP layer
(len(client.calls) == 1) and did not return an "Error: ..." string.
"""
import json

import pytest
from pydantic import ValidationError

import qa_harness as H
import fixtures_core_crm as F

# MAX_LIMIT as the running server actually sees it (source of truth, not a literal).
MAX_LIMIT = H.load_module("lawmatics_core").MAX_LIMIT

# The nine entities owned by this shard.
SHARD_ENTITIES = (
    "contact", "company", "matter", "user", "note",
    "task", "subtask", "comment", "interaction",
)

_BY_NAME = {r.name: r for r in H.iter_tools()}


def _rec(verb: str, entity: str) -> H.ToolRec:
    """Exact-name tool lookup (never substring -- 'task' must not catch task_status)."""
    name = f"lawmatics_list_{entity}s" if verb == "list" else f"lawmatics_{verb}_{entity}"
    rec = _BY_NAME.get(name)
    assert rec is not None, f"expected tool {name!r} not registered"
    return rec


def _required_fields(rec: H.ToolRec) -> list[str]:
    return [f for f, fi in rec.model.model_fields.items() if fi.is_required()]


# Parametrization cases (entity, rec) so tests never reverse-map rec -> entity.
LIST_CASES = [(e, _rec("list", e)) for e in SHARD_ENTITIES]
CREATE_CASES = [(e, _rec("create", e)) for e in SHARD_ENTITIES]

CREATE_WITH_REQUIRED = [(e, r) for e, r in CREATE_CASES if _required_fields(r)]
CREATE_NO_REQUIRED = [e for e, r in CREATE_CASES if not _required_fields(r)]


# --------------------------------------------------------------------------- #
# Sanity: this shard really is the 9 expected entities x 5 CRUD tools, all core.
# --------------------------------------------------------------------------- #
def test_shard_inventory():
    for e in SHARD_ENTITIES:
        for verb in ("list", "get", "create", "update", "delete"):
            rec = _rec(verb, e)
            assert rec.server == "lawmatics_core", f"{rec.name} unexpectedly in {rec.server}"


# --------------------------------------------------------------------------- #
# (a) MARKDOWN branch -- fmt() MARKDOWN path, currently untested.
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("entity,rec", LIST_CASES, ids=[e for e, _ in LIST_CASES])
def test_list_markdown_branch(entity, rec):
    kwargs = H.build_kwargs(rec)          # required-only (list tools: none)
    kwargs["response_format"] = "markdown"
    params = rec.model(**kwargs)
    result, client = H.invoke(rec, response=F.list_fixture(entity), params=params)

    # Handler must have actually reached the HTTP layer (guards handle_error() strings).
    assert len(client.calls) == 1, f"{rec.name} never reached HTTP layer"
    assert isinstance(result, str) and result.strip(), "markdown result must be non-empty str"
    assert not result.startswith("Error"), f"handler returned an error string: {result[:120]!r}"
    # MARKDOWN output is key/value lines ('**k**: v'), NOT a JSON object dump.
    assert not result.lstrip().startswith("{"), "markdown must not be a JSON object dump"
    assert "**" in result, "expected fmt() MARKDOWN key/value rendering"


@pytest.mark.parametrize("entity,rec", LIST_CASES, ids=[e for e, _ in LIST_CASES])
def test_list_json_branch_contrast(entity, rec):
    # Default (JSON) format DOES produce a JSON object -- proves markdown genuinely differs.
    result, client = H.invoke(rec, response=F.list_fixture(entity))
    assert len(client.calls) == 1
    assert result.lstrip().startswith("{"), "default JSON format should emit a JSON object"
    json.loads(result)  # must be valid JSON


# --------------------------------------------------------------------------- #
# (b) Pagination MAX_LIMIT clamp.
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("entity,rec", LIST_CASES, ids=[e for e, _ in LIST_CASES])
def test_list_pagination_clamp(entity, rec):
    # A real MCP client is stopped at the schema: limit has le=MAX_LIMIT.
    with pytest.raises(ValidationError):
        rec.model(limit=MAX_LIMIT + 400)

    # Bypass schema validation to exercise the pp() runtime clamp (min(limit, MAX_LIMIT)).
    valid = H.build_params(rec)
    params = rec.model.model_construct(**{**valid.__dict__, "limit": 500})
    result, client = H.invoke(rec, response=F.list_fixture(entity), params=params)

    assert client.calls, f"{rec.name} never reached HTTP layer"
    method, path, kw = client.calls[0]
    assert method == "GET"
    qp = kw.get("params", {})
    assert qp.get("limit") == MAX_LIMIT, f"limit not clamped to {MAX_LIMIT}: {qp!r}"


# --------------------------------------------------------------------------- #
# (c) Required-field rejection on create tools.
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "entity,rec", CREATE_WITH_REQUIRED, ids=[e for e, _ in CREATE_WITH_REQUIRED]
)
def test_create_missing_required_rejected(entity, rec):
    valid_kwargs = H.build_kwargs(rec)            # all required fields, valid dummies
    drop = _required_fields(rec)[0]
    partial = {k: v for k, v in valid_kwargs.items() if k != drop}
    with pytest.raises(ValidationError):
        rec.model(**partial)


def test_create_tools_with_no_required_fields_are_pinned():
    # Contract snapshot: exactly these two create tools accept an empty POST body.
    # (Documented bodies require identifiers -- see the field-drift report.)
    assert set(CREATE_NO_REQUIRED) == {"matter", "interaction"}
