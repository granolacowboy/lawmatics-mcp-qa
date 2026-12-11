# lawmatics-mcp-qa

Four domain-specific MCP servers for the Lawmatics API, generated from one source of truth,
and the contract-test harness that verifies them. Together the servers replace a single
172-tool server. The harness in `tests/` is the focus of the repository.

## Why split

| Problem | Monolith (172 tools) | Split (4 servers) |
|---------|---------------------|-------------------|
| Context window cost | ~50-100K tokens in tool schemas | ~5-25K per active server |
| Tool selection accuracy | Degrades with 172 options | 10-113 tools per domain |
| Startup time | All tools load always | Load only what is needed |
| Maintenance | One change risks everything | Domain isolation |

## Server inventory

| Server | File | Port | Tools | Domains |
|--------|------|------|-------|---------|
| **Core** | `lawmatics_core.py` | 8101 | 113 | Contacts, Matters, Companies, Users, Tags, Custom Fields, Practice Areas, Pipelines, Stages, Relationships, Notes, Tasks, Interactions, Addresses, Phone Numbers, Email Addresses |
| **Intake** | `lawmatics_intake.py` | 8102 | 25 | Forms, Form Entries, Form Submit, Appointments, Events, Event Types, Locations, Appointment Types |
| **Marketing** | `lawmatics_marketing.py` | 8103 | 10 | Email Campaigns, Campaign Stats, Marketing Campaigns, Marketing Sources, Custom Emails |
| **Billing** | `lawmatics_billing.py` | 8104 | 27 | Invoices, Time Entries, Expenses, Transactions, Files, Folders, File Download |

Every server includes `lawmatics_raw_request` as an escape hatch.

## QA harness

The harness treats the four servers as the system under test and pins every assertion to the
generator's own domain tables (`generate_split_servers.py`), so coverage cannot drift from the
source of truth.

- `tests/qa_harness.py` enumerates every registered tool across all four servers, derives each
  tool's expected HTTP method and resolved path from the generator tables, builds a valid input
  model for each, and injects a recording client. A handler test passes only if the handler
  reached the HTTP layer, because the generated error handler swallows exceptions.
- Contract, schema, negative-contract, context-injection and per-domain modules build on it.
- `tools/mutation_proof.py` runs the handler assertions against the real handler, a no-op
  mutant and a wrong-route mutant, proving the tests depend on the runtime HTTP call rather
  than the schema.
- `tools/handshake_capture.py` starts each server over stdio and confirms the registered tool
  count matches the inventory.
- `docs/QA_REPORT.md` records the findings; `docs/coverage-table.md` lists per-tool coverage.

```bash
pip install -r requirements.txt
pytest                          # 2430 passed, 135 skipped
python tools/mutation_proof.py
python tools/handshake_capture.py
```

Fixtures are synthetic. The suite makes no network calls.

## Running the servers

### stdio

Merge `mcp-config.example.json` into the MCP client configuration, update the paths and
populate `.env`.

```bash
LAWMATICS_ACCESS_TOKEN=xxx python lawmatics_core.py
```

### Docker Compose (streamable HTTP)

```bash
cp .env.example .env    # add credentials
docker compose up -d --build
```

The servers listen on ports 8101 to 8104. See finding F2 in `docs/QA_REPORT.md` before relying
on this transport.

## Regenerating

```bash
python generate_split_servers.py
```

The generator reads the domain definitions and writes all four server files. To add an
endpoint, edit `CRUD_DOMAINS` or `READ_ONLY_LIST` and assign it to a server through the
`*_CRUD` / `*_READONLY` lists.

## License

MIT. See `LICENSE`.
