"""
Additive contract tests for the "imb" shard (intake + marketing + billing) of
the split Lawmatics MCP servers.

Scope (owned files only): tests/fixtures_imb.py + this file. Nothing else edited.

These tests are DESCRIPTION-AGNOSTIC (they never assert on description prose, so
the parallel description-rewrite task cannot break them) and PASS against the
CURRENT generated servers. They pin the *current* handler behaviour — the
generator-vs-docs field/route drift is reported separately, not asserted here
(asserting drift would make the suite red on purpose).

Covered:
  (a) markdown branch of fmt()  — read tools with response_format
  (b) pagination clamp          — pp() clamps limit>MAX to 100 (list tools)
  (c) required-field rejection  — create + special-POST tools reject missing req
  (d) special-tool route smoke  — submit_form / download_file / stats hit the
                                  exact method+path the handler builds
"""
import pytest
from pydantic import ValidationError

import qa_harness as H
import fixtures_imb as F

IMB_SERVERS = {"lawmatics_intake", "lawmatics_marketing", "lawmatics_billing"}

RECS = [r for r in H.iter_tools() if r.server in IMB_SERVERS]

LIST_RECS = [r for r in RECS if r.kind == "list"]
GET_RECS = [r for r in RECS if r.kind == "get"]
CREATE_RECS = [r for r in RECS if r.kind == "create"]
SPECIAL_RECS = [r for r in RECS if r.kind == "special"]

# Read tools that expose response_format (excludes download_file / submit_form,
# whose input models have no response_format field).
MD_RECS = [
    r for r in RECS
    if r.kind in ("list", "get", "special") and "response_format" in r.model.model_fields
]

# create + special-POST tools that HAVE at least one required field.
# (lawmatics_create_event is intentionally absent — see test below — because its
# create model declares zero required fields.)
POST_RECS = CREATE_RECS + [r for r in SPECIAL_RECS if r.method == "POST"]
REJECT_RECS = [
    r for r in POST_RECS
    if any(f.is_required() for f in r.model.model_fields.values())
]


def _ids(recs):
    return [r.name for r in recs]


def _by_name(name):
    return next(r for r in RECS if r.name == name)


# --------------------------------------------------------------------------- #
# Sanity: guard against an empty parametrize silently reporting "green".
# --------------------------------------------------------------------------- #
def test_shard_partitions_nonempty():
    assert RECS, "no imb tools discovered"
    assert LIST_RECS and GET_RECS and CREATE_RECS and SPECIAL_RECS
    assert MD_RECS and REJECT_RECS
    # The three special read/submit tools this shard is responsible for exist.
    names = {r.name for r in RECS}
    assert {
        "lawmatics_submit_form",
        "lawmatics_download_file",
        "lawmatics_get_email_campaign_stats",
        "lawmatics_create_transaction",
    } <= names


# --------------------------------------------------------------------------- #
# (a) markdown branch: read tool with response_format="markdown" returns a
#     non-empty string that is NOT JSON (does not start with '{').
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rec", MD_RECS, ids=_ids(MD_RECS))
def test_markdown_branch_non_json(rec):
    kind = "list" if rec.kind == "list" else "single"
    kwargs = {**H.build_kwargs(rec), "response_format": "markdown"}
    params = rec.model(**kwargs)
    result, _client = H.invoke(rec, response=F.fixture_for(rec.name, kind), params=params)
    assert isinstance(result, str)
    assert result.strip(), f"{rec.name}: markdown output empty"
    assert not result.lstrip().startswith("{"), (
        f"{rec.name}: markdown output looks like JSON (fmt() MARKDOWN branch not taken)"
    )


# --------------------------------------------------------------------------- #
# (b) pagination clamp: pp() clamps limit>MAX_LIMIT down to 100.
#     Two layers, both documented here:
#       - the input schema rejects limit=500 outright (Field le=100), and
#       - when that guard is bypassed, pp() still clamps to 100.
#     model_construct() is used deliberately: it is the only way to inject
#     limit=500 past validation so the *handler* (and pp()) actually runs and
#     records the outgoing query params. (Corollary finding: given le=100, the
#     pp() clamp is dead code for validated input — see field-drift report.)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rec", LIST_RECS, ids=_ids(LIST_RECS))
def test_pagination_clamp(rec):
    # Layer 1: schema refuses an over-max limit.
    with pytest.raises(ValidationError):
        rec.model(limit=500)
    # Layer 2: bypass validation, run the handler, inspect the recorded query.
    params = rec.model.model_construct(limit=500)
    _result, client = H.invoke(rec, params=params)
    assert client.calls, f"{rec.name}: handler recorded no HTTP call"
    method, _path, kw = client.calls[0]
    assert method == "GET"
    assert kw.get("params", {}).get("limit") == 100, (
        f"{rec.name}: expected clamped limit=100, got {kw.get('params')}"
    )


# --------------------------------------------------------------------------- #
# (c) required-field rejection: dropping one required field raises
#     ValidationError for every create + special-POST tool that has one.
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rec", REJECT_RECS, ids=_ids(REJECT_RECS))
def test_missing_required_field_rejected(rec):
    kwargs = H.build_kwargs(rec)  # required fields only
    required = [f for f, i in rec.model.model_fields.items() if i.is_required()]
    assert required, f"{rec.name}: expected at least one required field"
    dropped = required[0]
    kwargs.pop(dropped, None)
    with pytest.raises(ValidationError):
        rec.model(**kwargs)


def test_create_event_has_no_required_fields():
    """Documents a real drift finding: unlike create_appointment (which requires
    matter_id/start_time/end_time) and every documented Event body (name +
    start_date + end_date), lawmatics_create_event declares ZERO required
    fields, so an empty create is accepted client-side. Kept as an explicit
    assertion so this gap is visible rather than a silently-skipped param."""
    rec = _by_name("lawmatics_create_event")
    required = [f for f, i in rec.model.model_fields.items() if i.is_required()]
    assert required == [], f"expected no required fields, found {required}"
    rec.model()  # constructs with everything omitted — no ValidationError


# --------------------------------------------------------------------------- #
# (d) special-tool route smoke: the handler reaches the exact method + path.
#     These pin CURRENT behaviour; two of these paths drift from the documented
#     API (download_file, stats) — see route-drift report.
# --------------------------------------------------------------------------- #
def test_submit_form_route():
    _result, client = H.invoke(_by_name("lawmatics_submit_form"))
    assert client.calls[0][0] == "POST"
    assert client.calls[0][1] == f"/forms/{H.DUMMY_ID}/submit"


def test_download_file_route():
    _result, client = H.invoke(_by_name("lawmatics_download_file"))
    assert client.calls[0][0] == "GET"
    assert client.calls[0][1] == f"/files/{H.DUMMY_ID}/download"


def test_get_email_campaign_stats_route():
    _result, client = H.invoke(_by_name("lawmatics_get_email_campaign_stats"))
    assert client.calls[0][0] == "GET"
    assert client.calls[0][1] == f"/email_campaigns/{H.DUMMY_ID}/stats"
