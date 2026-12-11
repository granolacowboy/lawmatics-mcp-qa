# QA report: split Lawmatics MCP servers

August 2026. Lawmatics API v1.22.0 (published May 26, 2026).

## Summary

- **Critical, fixed.** Every tool failed on a real `tools/call`. Handlers declared `ctx=None`
  without a type, so FastMCP never injected the request context and each call returned a
  swallowed `AttributeError` with `isError: false`. A list-only smoke test cannot detect this.
  The generator now emits `ctx: Context | None = None`. The context-injection suite went from
  350 failures to 0, with no other change to schemas, routes or annotations.
- **Drift from the live API, documented, not yet fixed.** Roughly 28 tools call routes the
  v1.22.0 documentation does not list, most write tools use field names the API does not
  accept, and pagination and filtering use the wrong query parameters. These need live
  verification before the generator is changed.

## Counts

| Figure | Value |
|---|---|
| Tool registrations | 175 (core 113, intake 25, marketing 10, billing 27) |
| Distinct tool names | 172 (`lawmatics_raw_request` is registered on all four servers) |
| Domain definitions | 40 (27 CRUD, 13 read-only) |

## Findings

| # | Severity | Status | Finding |
|---|---|---|---|
| F1 | Critical | Fixed | Untyped `ctx` prevented context injection, so all 175 registrations failed on a real call. |
| F2 | High | Open | The `streamable_http` entrypoint fails under `mcp` 1.29: `run()` rejects `port=` and the transport literal must be `streamable-http`. stdio is unaffected. |
| F3 | High | Open | About 28 to 34 tools target routes absent from v1.22.0, including appointment CRUD (now `/events`), form entries (`/forms/{id}/entries`), subtasks and comments (nested under `/tasks/{id}`), sub-statuses (`/sub_statuses`) and file download (`/files/download/{id}`). Matter routes may rely on an undocumented `/matters` alias of `/prospects`. |
| F4 | High | Open | Pagination sends `limit` and `offset`; the API paginates with `?page=N`. |
| F5 | Low | Open | The v1.22.0 Collections and Collection Items endpoints are not generated. |
| F6 | Medium | Open | List filters use `?field=value`; the API uses `filter_by`, `filter_on` and `filter_operator`. |
| F7 | High | Open | Many create and update tools send field names the API does not use, for example note `content` instead of `body` with `notable_*`. |
| F8 | Low | Won't fix | Several tool names are mis-pluralized (`_companys`, `_addresss`). Renaming would break existing clients. |
| F9 | High | Open | Financial writes send dollar amounts under unrecognized keys; the API expects `amount_cents`, `cost_cents` and `rate_cents`, plus `transaction_type` and `transactable_type`. |

## Method

| Check | Result |
|---|---|
| Baseline smoke suite before new tests | Pass |
| Regeneration changes descriptions only | Pass: 172 of 172 descriptions, no schema, route or annotation drift |
| Handshake count equals inventory | Pass: 175 registrations, 172 names |
| Mutation proof on 15 sampled tools | Pass: real handler passes; no-op and wrong-route mutants fail |
| Coverage | Every tool name has at least one passing contract test (minimum 12, median 13, maximum 52 cases) |
| Static analysis | ruff and mypy findings are stylistic or pre-existing; the F1 fix adds none. pip-audit reports no known vulnerabilities |

The 135 skipped cases are the pagination test on non-list tools.

## Scope

Expected routes in the contract suite derive from the same generator as the handlers, so the
suite proves that handlers conform to the generator's specification. It cannot detect drift
between the generator and the live API; findings F3 to F9 come from a separate diff against
the published v1.22.0 API collection. The two checks are complementary.

No live data was read or written. The only live request was one unauthenticated call that
returned 401 while verifying F1.

## Next steps

1. Fix routes (F3), pagination (F4), filters (F6), write fields (F7) and cent amounts (F9) in
   the generator, regenerate, and verify each against the live API.
2. Fix the HTTP transport (F2).
3. Add a smoke test that issues a real `tools/call`, not only `tools/list`.
4. Generate the Collections endpoints (F5) once their body fields are confirmed.
