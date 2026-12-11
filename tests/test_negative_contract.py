"""
Per-tool negative-path contract tests: the input models must reject malformed
input (extra=forbid) and enforce required fields. One case per registered tool.
"""
import pytest
from pydantic import ValidationError

import qa_harness as H

RECS = H.iter_tools()
IDS = [f"{r.server.split('_')[-1]}:{r.name}" for r in RECS]

REQ_RECS = [r for r in RECS if H.has_required(r)]
REQ_IDS = [f"{r.server.split('_')[-1]}:{r.name}" for r in REQ_RECS]


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_rejects_unknown_field(rec):
    kwargs = {**H.build_kwargs(rec), "_definitely_not_a_field": "x"}
    with pytest.raises(ValidationError):
        rec.model(**kwargs)


@pytest.mark.parametrize("rec", REQ_RECS, ids=REQ_IDS)
def test_rejects_missing_required(rec):
    with pytest.raises(ValidationError):
        rec.model()  # all fields omitted; at least one is required
