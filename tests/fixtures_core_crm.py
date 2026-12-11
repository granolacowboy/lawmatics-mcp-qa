"""
Synthetic JSON:API response fixtures for the "core-crm" shard.

Entities: contact, company, matter, user, note, task, subtask, comment, interaction.

Every value here is OBVIOUSLY-FAKE placeholder data:
  * emails  -> *@example.com
  * phones  -> +1-555-01xx   (reserved fictional 555-01xx range)
  * names   -> "Test <Thing> A"
No real or real-looking client data appears in this file (grep-verified: the only
'@' occurrences are @example.com; the only phone shapes are +1-555-01xx).

Shape mirrors what the Lawmatics v1 API returns and what fmt() consumes:
  single -> {"data": {"id","type","attributes":{...}}, ...}
  list   -> {"data": [ {...}, ... ], "meta": {...}}
The top level is always a dict so fmt()'s MARKDOWN branch renders key/value lines.
"""

# A single deterministic id (kept in step with qa_harness.DUMMY_ID).
DUMMY_ID = "id_test_1"


def _single(etype: str, attrs: dict) -> dict:
    return {
        "data": {"id": DUMMY_ID, "type": etype, "attributes": dict(attrs)},
        "_synthetic": True,
    }


def _list(etype: str, rows: list[dict]) -> dict:
    return {
        "data": [
            {"id": f"id_test_{i}", "type": etype, "attributes": dict(a)}
            for i, a in enumerate(rows, start=1)
        ],
        # Mirrors the documented List-response meta block (page-number pagination).
        "meta": {"total_pages": 1, "limit_per_page": 25, "total_entries": len(rows)},
        "_synthetic": True,
    }


# --------------------------------------------------------------------------- #
# Per-entity attribute rows (fake placeholders only)
# --------------------------------------------------------------------------- #
_ATTRS: dict[str, list[dict]] = {
    "contact": [
        {"first_name": "Test", "last_name": "Contact A",
         "email": "contact.a@example.com", "phone": "+1-555-0142"},
        {"first_name": "Test", "last_name": "Contact B",
         "email": "contact.b@example.com", "phone": "+1-555-0143"},
    ],
    "company": [
        {"name": "Test Company A", "email": "company.a@example.com",
         "phone": "+1-555-0144", "website": "https://example.com"},
    ],
    "matter": [
        {"case_title": "Test Matter A", "first_name": "Test", "last_name": "Matter A",
         "email": "matter.a@example.com", "phone": "+1-555-0145", "status": "active"},
    ],
    "user": [
        {"first_name": "Test", "last_name": "User A",
         "email": "user.a@example.com", "role": "attorney"},
    ],
    "note": [
        {"name": "Test Note A", "body": "Fake note body for QA fixtures."},
    ],
    "task": [
        {"name": "Test Task A", "description": "Fake task for QA fixtures.",
         "priority": "low", "done": False},
    ],
    "subtask": [
        {"body": "Test Subtask A", "done": False},
    ],
    "comment": [
        {"body": "Test Comment A"},
    ],
    "interaction": [
        {"interaction_type": "call", "body": "Fake interaction for QA fixtures.",
         "happened_at": "2024-01-01T00:00:00Z"},
    ],
}

# JSON:API "type" strings (fake; kept close to the real resource names).
_TYPE: dict[str, str] = {
    "contact": "contact", "company": "company", "matter": "prospect",
    "user": "user", "note": "note", "task": "task", "subtask": "subtask",
    "comment": "comment", "interaction": "interaction",
}

ENTITIES = tuple(_ATTRS.keys())


def single_fixture(entity: str) -> dict:
    """A single-record JSON:API response for one core-crm entity."""
    return _single(_TYPE[entity], _ATTRS[entity][0])


def list_fixture(entity: str) -> dict:
    """A list JSON:API response (with meta) for one core-crm entity."""
    return _list(_TYPE[entity], _ATTRS[entity])


# Convenience mappings some tests iterate over.
SINGLE = {e: single_fixture(e) for e in ENTITIES}
LIST = {e: list_fixture(e) for e in ENTITIES}
