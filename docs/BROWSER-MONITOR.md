# Local browser monitor

The browser UI is at **http://127.0.0.1:4318/** with the default telemetry port.
It reuses the collector's loopback listener and existing SQLite stores. The
previous OTLP endpoint alone was not a dashboard. Native views remain available.

## Start, stop and scope

```powershell
python -m localagentbridge --config config.local.toml dashboard --web --open
python -m localagentbridge --config config.local.toml monitor status
python -m localagentbridge --config config.local.toml monitor stop
```

Use the same explicit configuration throughout. The foreground start owns
collection; another start reuses that owner. Closing a browser does not stop
collection. Startup is on demand, without a login service or scheduled task.
Desktop launchers should pin the package and config and retain bounded error logs.
This machine's paths are recorded in its private operator guide.

Set `approved_projects` to permitted repository roots. When omitted, the browser
command uses `source_root`; startup requires a scope. Do not implicitly include
home directories, personal histories or employer projects. The rollout reader
retains counters and lifecycle metadata, never message bodies or memories.
`widget --show` immediately opens the existing tray widget; `companion dock`
opens the native job view. Monitoring does not start workers, Docker or models.

## Reading measurements

The UI provides project/time/state filters, paginated history, per-task test and
review details, model totals, daily trends and a local JSON export. The execution
paths table compares observed direct Codex, local implementation and advisory
records; workloads differ, so those aggregates alone do not establish savings.
Whole-session task bindings follow the selected cloud stream across configured
stores. Conflicting bindings are reported and remain unattributed. Outcome rates
use terminal attempts, including cancelled/interrupted attempts. Retries are
separate attempts. State filters apply to the history list; project/time filters
apply to usage and overview. Trends use UTC days.

Provider receipts, rollout deltas, optional OTel and imported CLI counters are
measured usage. Cached input is part of input; reasoning is part of output.
Repeated context counts again when a provider reports another request. The
existing stream selector chooses the greater observed cloud total per session
and model, preferring OTel on ties, rather than summing overlapping channels.
That selection does not prove complete coverage.

Accounting labels differ from executor run IDs. Original local session/job IDs
can establish repository attribution even when a binding uses a named accounting
run. Missing cloud task attribution, iteration and intervention counts remain
unknown. A known subtotal is not a complete cost. These are scoped observations,
not account-wide billing totals. **Avoided cloud tokens and monetary savings
remain unavailable** without equivalent accepted workloads and full supervision
costs. Token reductions do not imply reduced subscription charges.

`companion contract-receipt-import` imports a complete dedicated-session
`codex exec --json` receipt with explicit model, repository and observed trial
start time. It validates counters, excludes text, retains failed turns with
unknown usage, and rejects conflicting session/turn imports. Do not treat resumed
fragments as separate sessions. Use existing accounting bindings for the entire
supervisor session; generation-only receipts omit planning and review.

## Security, capacity and recovery

The authoritative stores remain `usage.sqlite3`, `companion/companion.sqlite3`
and `companion/usage/usage.sqlite3`. Historical browser reads do not migrate them.
`monitor_data_dirs` may explicitly add up to eight other existing state directories
for read-only inspection, such as isolated qualification runs. Project filtering
still applies; this does not enable workers or additional collector listeners.
Writer migrations are additive. `telemetry_max_bytes` defaults to 256 MiB per
usage store; page ceilings and capacity checks stop new writes/work at capacity.
This is a capacity preflight, not a durable per-task reservation. No history is
automatically deleted. Scans cap at 100,000 rows/table and label truncation.
Existing per-attempt artifact limits and operator disk provisioning still apply.

The listener binds only 127.0.0.1. Browser routes validate Host, Origin and fetch
site, expose no mutations or arbitrary filesystem paths, and disable framing
and CORS. This local same-user view is not authentication against other local
accounts. The existing OTLP POST route remains supported.

| Problem | Recovery |
|---|---|
| No connection | Check `monitor status`, startup log and `bridge.log`; start with the same config. |
| Port occupied | Identify its owner. Stop only the known collector using its config; no silent alternate port. |
| Owner lacks web view | Stop its owner, then start the pinned browser package. |
| Missing history | Check scope and session/run attribution; do not guess a repository or task. |
| Full/busy/unreadable store | Preserve a SQLite backup, fix permissions or explicitly review archive/capacity. Never delete live WAL files. |
| Crashed owner | Restart; existing process-identity locking recovers stale ownership. Old generation stop requests do not stop the new owner. |

Rollback stops only the monitor and launches the previous frozen package/config.
Keep database backups and newer receipts; do not downgrade by deleting history.
The monitor installation does not upgrade the accepted implementation worker.
See [verification](LOCAL-FIRST-STATUS.md) and
[comparison status](benchmarks/2026-10-29-local-first.md).
