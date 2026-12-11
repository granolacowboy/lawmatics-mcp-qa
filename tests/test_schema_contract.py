"""
Per-tool schema contract tests (one case per registered tool, all servers).

Asserts each tool's MCP inputSchema is a valid JSON Schema, models its params
with extra=forbid, keeps the ResponseFormat enum consistent with the generator
source, and that required fields are all defined. Description content is NOT
asserted (Task 3 rewrites descriptions; tests stay description-agnostic).
"""
import pytest
from jsonschema import Draft202012Validator

import qa_harness as H

RECS = H.iter_tools()
IDS = [f"{r.server.split('_')[-1]}:{r.name}" for r in RECS]


def _params_model_def(rec):
    ref = rec.schema["properties"]["params"]["$ref"].split("/")[-1]
    return rec.schema["$defs"][ref]


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_input_schema_is_valid_jsonschema(rec):
    # Raises SchemaError if the emitted schema is not a valid Draft 2020-12 schema.
    Draft202012Validator.check_schema(rec.schema)
    assert rec.schema.get("type") == "object"


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_params_present_and_required(rec):
    s = rec.schema
    assert "params" in s.get("properties", {}), f"{rec.name}: no 'params' property"
    assert "params" in s.get("required", []), f"{rec.name}: 'params' not required"


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_params_model_forbids_extra(rec):
    md = _params_model_def(rec)
    assert md.get("additionalProperties") is False, (
        f"{rec.name}: params model missing extra=forbid (additionalProperties:false)"
    )


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_required_fields_are_defined_properties(rec):
    md = _params_model_def(rec)
    props = set(md.get("properties", {}).keys())
    for req in md.get("required", []):
        assert req in props, f"{rec.name}: required field '{req}' not in properties"


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_response_format_enum_consistent(rec):
    defs = rec.schema.get("$defs", {})
    if "ResponseFormat" in defs:
        assert set(defs["ResponseFormat"]["enum"]) == {"markdown", "json"}, (
            f"{rec.name}: ResponseFormat enum drifted from generator source"
        )


@pytest.mark.parametrize("rec", RECS, ids=IDS)
def test_name_and_nonempty_description(rec):
    assert rec.name.startswith("lawmatics_"), f"bad tool name {rec.name}"
    assert rec.description.strip(), f"{rec.name}: empty description"
