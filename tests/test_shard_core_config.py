"""
Additive contract tests for the "core-config" QA shard.

Entities (this shard only): tag, task_status, relationship, relationship_type,
phone_number, email_address, address, practice_area, custom_field,
custom_contact_type, matter_sub_status, pipeline, pipeline_stage,
timeline_activity.

These tests are DESCRIPTION-AGNOSTIC (they never assert on tool.description text)
and pin themselves to the generator's own route table via qa_harness.iter_tools(),
so tool names are DERIVED (not hand-typed) — the generator's naive pluralizer
produces oddities like `lawmatics_list_task_statuss` / `list_email_addresss` /
`list_timeline_activitys` that hardcoding would get wrong.

Coverage:
  (a) markdown branch  — every get tool, response_format="markdown" -> non-empty
      string that is not JSON (exercises fmt() MARKDOWN path).
  (b) pagination clamp — every list tool: schema rejects limit=500 (le=100), and
      the pp() clamp (reached via model_construct) records limit==100.
  (c) required-field rejection — every create tool: dropping one required field
      raises pydantic.ValidationError.
"""
import pydantic
import pytest

import fixtures_core_config as FX
import qa_harness as H

# --------------------------------------------------------------------------- #
# Shard membership: pin to entity API paths (generator paths), derive tool recs.
# --------------------------------------------------------------------------- #
PATH_TO_ENTITY = {
    "/tags": "tag",
    "/task_statuses": "task_status",
    "/relationships": "relationship",
    "/relationship_types": "relationship_type",
    "/phone_numbers": "phone_number",
    "/email_addresses": "email_address",
    "/addresses": "address",
    "/practice_areas": "practice_area",
    "/custom_fields": "custom_field",
    "/custom_contact_types": "custom_contact_type",
    "/matter_sub_statuses": "matter_sub_status",   # NOTE: real API route is /sub_statuses
    "/pipelines": "pipeline",
    "/stages": "pipeline_stage",
    "/activities": "timeline_activity",
}
SHARD_PATHS = set(PATH_TO_ENTITY)

_ALL = H.iter_tools()
_CORE = [r for r in _ALL if r.server == "lawmatics_core"]

LIST_RECS = [r for r in _CORE if r.kind == "list" and r.path in SHARD_PATHS]
CREATE_RECS = [r for r in _CORE if r.kind == "create" and r.path in SHARD_PATHS]
GET_RECS = [r for r in _CORE if r.kind == "get" and r.path.rsplit("/", 1)[0] in SHARD_PATHS]


def _list_id(r):
    return r.name


def _entity_of_get(rec):
    return PATH_TO_ENTITY[rec.path.rsplit("/", 1)[0]]


def _entity_of(rec):
    return PATH_TO_ENTITY[rec.path]


# Sanity: the shard is fully enumerated (14 CRUD+RO entities => 14 list, 14 get,
# 11 create since pipeline/pipeline_stage/timeline_activity are read-only).
def test_shard_enumeration_complete():
    assert len(LIST_RECS) == 14, [r.name for r in LIST_RECS]
    assert len(GET_RECS) == 14, [r.name for r in GET_RECS]
    assert len(CREATE_RECS) == 11, [r.name for r in CREATE_RECS]


# --------------------------------------------------------------------------- #
# (a) markdown branch — fmt() MARKDOWN path yields non-JSON, non-empty text.
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rec", GET_RECS, ids=_list_id)
def test_markdown_branch_non_json(rec):
    kwargs = H.build_kwargs(rec)          # fills the required *_id with DUMMY_ID
    kwargs["response_format"] = "markdown"  # str is coerced to ResponseFormat.MARKDOWN
    params = rec.model(**kwargs)
    fixture = FX.SINGLE[_entity_of_get(rec)]
    result, client = H.invoke(rec, response=fixture, params=params)
    assert isinstance(result, str)
    assert result.strip(), f"{rec.name}: markdown output was empty"
    # MARKDOWN path renders dicts as "**key**: value" lines, never a raw JSON object.
    assert not result.lstrip().startswith("{"), (
        f"{rec.name}: markdown output looks like JSON: {result[:60]!r}"
    )
    assert client.calls, f"{rec.name}: handler never reached the HTTP layer"


# --------------------------------------------------------------------------- #
# (b) pagination clamp — TWO layers of defense, both asserted:
#   layer 1: the input schema itself rejects limit>100 (le=MAX_LIMIT) at
#            construction, so an over-limit request never even reaches pp();
#   layer 2: pp()'s min(limit, 100) clamp (the deliverable's literal assertion).
#            It is only reachable by bypassing schema validation with
#            model_construct — i.e. in normal operation layer 1 fires first and
#            layer 2 is redundant. Both are pinned so a regression in either shows.
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rec", LIST_RECS, ids=_list_id)
def test_pagination_limit_rejected_by_schema(rec):
    with pytest.raises(pydantic.ValidationError):
        rec.model(limit=500)


@pytest.mark.parametrize("rec", LIST_RECS, ids=_list_id)
def test_pagination_clamp_records_100(rec):
    # Bypass schema validation to drive the value into the handler's pp() clamp.
    # model_construct fills declared defaults (offset=0, response_format=JSON,
    # and any Optional filter fields => None), so filters stay unset.
    params = rec.model.model_construct(limit=500)
    _, client = H.invoke(rec, params=params)
    assert len(client.calls) == 1, f"{rec.name}: expected exactly one HTTP call"
    _method, _path, kw = client.calls[0]
    assert kw.get("params", {}).get("limit") == 100, (
        f"{rec.name}: limit not clamped to 100 -> {kw.get('params')}"
    )


# --------------------------------------------------------------------------- #
# (c) required-field rejection — dropping any one required create field fails
#     pydantic validation (extra=forbid model, required fields declared).
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rec", CREATE_RECS, ids=_list_id)
def test_create_missing_required_field_rejected(rec):
    kwargs = H.build_kwargs(rec)  # required-only, valid dummies
    assert kwargs, f"{rec.name}: expected at least one required field"
    victim = sorted(kwargs)[0]
    del kwargs[victim]
    with pytest.raises(pydantic.ValidationError):
        rec.model(**kwargs)
