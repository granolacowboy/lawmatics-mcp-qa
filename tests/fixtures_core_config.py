"""
Synthetic JSON:API response fixtures for the "core-config" QA shard.

Entities: tag, task_status, relationship, relationship_type, phone_number,
email_address, address, practice_area, custom_field, custom_contact_type,
matter_sub_status, pipeline, pipeline_stage, timeline_activity.

ALL DATA IS OBVIOUSLY-FAKE PLACEHOLDER DATA. No real client data, no real
Lawmatics values. Emails are @example.com, phones are +1-555-01xx, names are
"Test X A". These dicts stand in for what the live API would return; the
RecordingClient hands them back to the handler unparsed, so shape only needs to
be plausible JSON:API. List envelopes carry the documented page-based meta shape
{total_pages, limit_per_page, total_entries} (v1.22.0 response meta).

Not a test module. Imported by tests/test_shard_core_config.py.
"""

# Per-entity fake attribute blocks. Keyed by the generator entity prefix.
# Field NAMES here intentionally mirror the *documented* API response bodies
# (e.g. phone/email use info + informationable_*, address uses zipcode) so the
# fixtures double as a readable record of the real contract — but every VALUE is
# synthetic.
ATTRS: dict[str, dict] = {
    "tag": {
        "name": "Test Tag A",
        "color": "#554433",
        "description": "A fake placeholder tag",
    },
    "task_status": {
        "name": "Test Status A",
        "color": "#112233",
    },
    "relationship": {
        "prospect_id": "id-fake-prospect-1",
        "contact_id": "id-fake-contact-1",
        "relationship_type_id": "id-fake-reltype-1",
    },
    "relationship_type": {
        "name": "Test Rel Type A",
        "is_repeatable": False,
    },
    "phone_number": {
        "label": "Home",
        "info": "+1-555-0142",
        "informationable_type": "Contact",
        "informationable_id": "id-fake-contact-1",
    },
    "email_address": {
        "label": "Work",
        "info": "user@example.com",
        "informationable_type": "Contact",
        "informationable_id": "id-fake-contact-1",
    },
    "address": {
        "label": "Home",
        "street": "100 Test Street",
        "street2": "Suite 5",
        "city": "Testville",
        "state": "CA",
        "zipcode": "90000",
    },
    "practice_area": {
        "name": "Test Area A",
        "color": "#000000",
    },
    "custom_field": {
        "name": "Test Field A",
        "type": "Contact",
        "field_type": "text",
    },
    "custom_contact_type": {
        "name": "Test Type A",
    },
    "matter_sub_status": {
        "name": "Test SubStatus A",
        "status": "hired",
    },
    "pipeline": {
        "name": "Test Pipeline A",
    },
    "pipeline_stage": {
        "name": "Test Stage A",
        "pipeline_id": "id-fake-pipeline-1",
    },
    "timeline_activity": {
        "activity_type": "note",
        "description": "A fake placeholder activity",
    },
}

# Documented v1.22.0 list-response meta shape (page-based pagination).
def _meta(total_entries: int) -> dict:
    return {"total_pages": 1, "limit_per_page": 25, "total_entries": total_entries}


def single(entity: str, rid: str | None = None) -> dict:
    """A JSON:API single-resource response for one entity (fake data)."""
    rid = rid or f"id-fake-{entity}-1"
    return {"data": {"id": rid, "type": entity, "attributes": dict(ATTRS[entity])}}


def collection(entity: str, n: int = 2) -> dict:
    """A JSON:API list response for one entity (fake data) with page meta."""
    data = [
        {"id": f"id-fake-{entity}-{i}", "type": entity, "attributes": dict(ATTRS[entity])}
        for i in range(1, n + 1)
    ]
    return {"data": data, "meta": _meta(n)}


# Eagerly-built maps for convenience in tests.
SINGLE: dict[str, dict] = {e: single(e) for e in ATTRS}
COLLECTION: dict[str, dict] = {e: collection(e) for e in ATTRS}
