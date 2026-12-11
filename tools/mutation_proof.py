"""Mutation proof: show the handler contract tests exercise the HANDLER, not just the
schema. For 15 sampled tools (all servers, all kinds) we run the exact assertions
from tests/test_handler_contract.py against (a) the real handler, (b) a no-op
mutant that never calls the API, (c) a wrong-route mutant. A test that merely
inspected the schema would pass all three; a real handler test passes only (a).

Run from the repository root: python tools/mutation_proof.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
import qa_harness as H  # noqa: E402

SAMPLE = [
    "lawmatics_list_contacts", "lawmatics_get_matter", "lawmatics_create_note",
    "lawmatics_update_task", "lawmatics_delete_contact", "lawmatics_get_me",
    "lawmatics_find_contact", "lawmatics_attach_tag", "lawmatics_raw_request",
    "lawmatics_list_appointments", "lawmatics_submit_form",
    "lawmatics_list_email_campaigns", "lawmatics_get_email_campaign_stats",
    "lawmatics_create_transaction", "lawmatics_download_file",
]

recs = {r.name: r for r in H.iter_tools()}


def assertions(rec, result, client):
    """The exact checks from test_handler_contract.py. Returns (ok, which_failed)."""
    if len(client.calls) != 1:
        return False, f"reaches_http_once (calls={len(client.calls)})"
    method, path, _ = client.calls[0]
    if (method, path) != (rec.method, rec.path):
        return False, f"method_and_path ({method} {path} != {rec.method} {rec.path})"
    parsed = json.loads(result)
    if rec.kind == "delete":
        if parsed != {"deleted": True, rec.id_field: H.DUMMY_ID}:
            return False, "return_shape(delete)"
    elif parsed != H.DEFAULT_FIXTURE:
        return False, "return_shape"
    return True, "-"


def run_handler(fn, rec):
    client, ctx = H.fake_ctx(H.DEFAULT_FIXTURE)
    params = H.build_params(rec)
    result = H.run(fn(params, ctx))
    return result, client


async def _noop(params, ctx=None):
    return ""


async def _wrong_route(params, ctx=None):
    api = ctx.request_context.lifespan_context["api"]
    await api.request("GET", "/__WRONG__")
    return json.dumps(H.DEFAULT_FIXTURE)


print(f"{'tool':38} {'kind':7} real  no-op   wrong-route")
print("=" * 78)
all_ok = True
for name in SAMPLE:
    rec = recs[name]
    # real
    r_res, r_cli = run_handler(rec.fn, rec)
    real_ok, _ = assertions(rec, r_res, r_cli)
    # no-op mutant
    n_res, n_cli = run_handler(_noop, rec)
    try:
        noop_ok, noop_why = assertions(rec, n_res, n_cli)
    except Exception as e:
        noop_ok, noop_why = False, type(e).__name__
    # wrong-route mutant
    w_res, w_cli = run_handler(_wrong_route, rec)
    wrong_ok, wrong_why = assertions(rec, w_res, w_cli)

    # For a valid, non-vacuous test: real PASS, both mutants FAIL.
    verdict = "EXERCISES-HANDLER" if (real_ok and not noop_ok and not wrong_ok) else "VACUOUS!"
    if verdict != "EXERCISES-HANDLER":
        all_ok = False
    print(f"{name:38} {rec.kind:7} {'PASS' if real_ok else 'FAIL':4}  "
          f"{'FAIL' if not noop_ok else 'pass':5}  {'FAIL' if not wrong_ok else 'pass':5}  {verdict}")

print("=" * 78)
print("Interpretation: real PASS + both mutants FAIL => the handler test's pass")
print("depends on the handler's runtime HTTP call (route+count), not the schema.")
print("Note (scope): expected routes derive from the generator source, so this")
print("proves handler-conforms-to-generator-spec. Generator-vs-live-API drift is")
print("is covered separately in docs/QA_REPORT.md.")
print()
print("Mutation proof:", "PASS, all 15 sampled tools exercise the handler." if all_ok else "FAIL")
sys.exit(0 if all_ok else 1)
