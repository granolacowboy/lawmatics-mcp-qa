"""
Synthetic JSON:API response fixtures for the "imb" shard
(intake + marketing + billing) of the split Lawmatics MCP servers.

Consumed by tests/test_shard_imb.py as the ``response`` argument to
qa_harness.invoke(), so handlers format a realistic payload instead of the
harness DEFAULT_FIXTURE. NONE of this touches the live API.

DATA POLICY: every value here is obviously-fake placeholder data only —
example.com emails, +1-555-01xx phones, "Test ..." names, "id_test_*" ids.
No real client data. (test_shard_imb.py greps this file to enforce it.)

Shape notes (mirrors the documented v1.22.0 collection):
  * single-resource fixtures: {"data": {"id","type","attributes":{...}}}
  * list fixtures:            {"data": [ ... ], "meta": {...}}
  * list "meta" uses the DOCUMENTED page-based pagination shape
    (current_page / limit_per_page), NOT the generator's limit/offset —
    so the fixture doubles as a record of the real response contract.
Every fixture's TOP LEVEL is a dict (required so fmt()'s markdown branch,
which only formats dicts, is actually exercised).
"""

# Fake, documented-style pagination meta (page-based; see Param Guide).
_META = {"current_page": 1, "total_pages": 1, "limit_per_page": 25, "total_entries": 1}


def _single(rtype, attrs, rid="id_test_1"):
    return {"data": {"id": rid, "type": rtype, "attributes": attrs}}


def _list(rtype, attrs, rid="id_test_1"):
    return {"data": [{"id": rid, "type": rtype, "attributes": attrs}], "meta": dict(_META)}


# --------------------------------------------------------------------------- #
# INTAKE
# --------------------------------------------------------------------------- #
SINGLE = {
    "appointment": _single("event", {
        "name": "Test Appointment A",
        "start_date": "2026-01-05T15:00:00-05:00",
        "end_date": "2026-01-05T15:30:00-05:00",
        "eventable_type": "Prospect", "eventable_id": "id_test_matter_1",
        "all_day": False,
    }, rid="id_test_appt_1"),
    "event": _single("event", {
        "name": "Test Event A",
        "description": "Placeholder event",
        "start_date": "2026-01-06T09:00:00-05:00",
        "end_date": "2026-01-06T10:00:00-05:00",
        "eventable_type": "Prospect", "eventable_id": "id_test_matter_1",
    }, rid="id_test_event_1"),
    "event_type": _single("event_type", {
        "name": "Test Event Type A", "duration": 30,
    }, rid="id_test_evtype_1"),
    "form": _single("form", {
        "name": "Test Form A", "published": True,
    }, rid="id_test_form_1"),
    "custom_form_entry": _single("form_entry", {
        "first_name": "Test", "last_name": "User",
        "email": "user@example.com", "phone": "+1-555-0142",
    }, rid="id_test_entry_1"),
    "location": _single("location", {
        "name": "Test Location A", "address": "100 Test St, Testville",
    }, rid="id_test_loc_1"),
    "appointment_type": _single("appointment_type", {
        "name": "Test Appointment Type A", "duration": 45,
    }, rid="id_test_apptype_1"),
    # ------------------------------------------------------------------- #
    # MARKETING
    # ------------------------------------------------------------------- #
    "email_campaign": _single("email_campaign", {
        "name": "Test Campaign A", "status": "sent",
    }, rid="id_test_camp_1"),
    "email_campaign_stats": _single("email_campaign_stats", {
        "opens": 0, "clicks": 0, "bounces": 0, "delivered": 0,
    }, rid="id_test_camp_1"),
    "custom_email": _single("custom_email", {
        "name": "Test Email Template A", "subject": "Hello from a placeholder",
    }, rid="id_test_cemail_1"),
    "marketing_campaign": _single("campaign", {
        "name": "Test Marketing Campaign A",
    }, rid="id_test_mktcamp_1"),
    "marketing_source": _single("source", {
        "name": "Test Source A",
    }, rid="id_test_src_1"),
    # ------------------------------------------------------------------- #
    # BILLING
    # ------------------------------------------------------------------- #
    "time_entry": _single("time_entry", {
        "description": "Placeholder work", "billable": True,
        "duration": 61.0, "rate_cents": 12000,
    }, rid="id_test_te_1"),
    "expense": _single("expense", {
        "description": "Placeholder expense", "billable": True,
        "cost_cents": 50000,
    }, rid="id_test_exp_1"),
    "file": _single("file", {
        "name": "Test-File-A.pdf", "content_type": "application/pdf",
    }, rid="id_test_file_1"),
    "folder": _single("folder", {
        "name": "Test Folder A",
    }, rid="id_test_folder_1"),
    "invoice": _single("invoice", {
        "number": "INV-TEST-001", "status": "open", "total_cents": 100000,
    }, rid="id_test_inv_1"),
    "transaction": _single("transaction", {
        "transaction_type": "credit", "amount_cents": 5000, "note": "",
    }, rid="id_test_txn_1"),
}

LISTS = {k: _list(v["data"]["type"], v["data"]["attributes"], v["data"]["id"])
         for k, v in SINGLE.items()}

# Generic fallbacks (still dicts, still fake).
GENERIC_SINGLE = _single("resource", {"probe": True, "note": "placeholder"})
GENERIC_LIST = _list("resource", {"probe": True, "note": "placeholder"})

# Longest / most-specific tokens first so e.g. "event_type" wins over "event"
# and "custom_form_entry" wins over "form".
_MATCH_ORDER = [
    "email_campaign_stats", "custom_form_entry", "appointment_type",
    "marketing_campaign", "marketing_source", "email_campaign",
    "custom_email", "event_type", "time_entry", "appointment",
    "transaction", "invoice", "location", "expense", "folder",
    "event", "form", "file",
]


def _token_for(tool_name: str):
    for tok in _MATCH_ORDER:
        if tok in tool_name:
            return tok
    return None


def fixture_for(tool_name: str, kind: str = "single"):
    """Best-effort per-entity fixture for a tool name (dict at top level)."""
    tok = _token_for(tool_name)
    table = LISTS if kind == "list" else SINGLE
    default = GENERIC_LIST if kind == "list" else GENERIC_SINGLE
    return table.get(tok, default) if tok else default
