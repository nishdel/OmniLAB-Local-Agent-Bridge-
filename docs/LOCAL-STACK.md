# Local application integration

This development work adds scoped application adapters around the existing LAB
controller. The source is under active qualification; deployment receipts, exact
image hashes and live acceptance results belong in the private installation's
evidence directory. Installed, configured, fixture-tested and live-qualified are
different states. Existing release and execution gates remain in force.

## Installation decision

Open WebUI remains the daily assistant. Native Ollama and its existing cache remain
the only chat-model service. Compose runs Open WebUI and CPU jevos as the small
core. OpenCode and its fixed-destination relay are an on-demand coding profile.
The installed native Odysseus remains a candidate; no second Odysseus database or
container has been created. OpenHands retains its existing on-demand contract
role. OpenClaw is not installed. Strata remains an inactive inference provider,
not a replacement decision model or an application agent.

The checked installation uses Open WebUI 0.12.3, OpenCode 1.19.5, jevos-v5 and
native Ollama 0.40.11. Images and model identities are pinned in private deployment
receipts. Docker's live VM limit is six CPUs and 6 GiB, with no WSL swap; each
application also has a container limit. Specialist services do not restart at
login. The login bootstrap starts only the reviewed core and does not load a chat
model or download software.

| Consolidated requirements | Implemented state | Remaining qualification |
|---|---|---|
| Preserve latest LAB work (1, 15) | Isolated successor worktree; reconciled knowledge work; separately hashed runtime snapshots; original worker profiles and mailbox unchanged | No promotion of a changed restricted-worker contract |
| Useful local delegation and measurement (2, 16) | Provider receipts, admission failures, routing, duration, task history and explicit unknown savings in the dashboard | Equivalent accepted baseline and full supervisor cost required for savings |
| Bounded local decisions (3, 4) | Deterministic commands; CPU jevos routing, compatible-definition selection and optional canonical-context ranking; uncertain results return to supervisor | jevos remains in shadow mode; initial cases did not meet the confidence threshold |
| Deployment and resources (5, 14) | Compose core, persistent private volumes, native model cache, explicit CPU/RAM/PID/log limits and on-demand coding profile | The large-model OpenCode probe failed the RAM floor; application admission now requires more headroom |
| Repository and Windows scope (6, 7) | Approved project broker, protected policies/skills, selected disposable coding workspace, exact single-use native-action approval and UAC runner | No Windows installer action is preapproved; add its exact catalog entry per task |
| Existing agents and skills (8) | 103 inventoried definitions/policies, original IDs, versions/hashes, complete skill bundles, paged lookup and explicit compatibility dispositions | Platform-specific tools remain supervisor-only; instruction availability does not install their dependencies |
| Shared knowledge (9) | All three application identities discovered six enrolled projects and returned identical canonical document hashes/revisions | Newly enrolled projects require an explicit registry scope; derived stale pages remain marked stale |
| Memory (10) | LAB is the durable owner for the daily assistant; native Open WebUI memory writers disabled; 16 existing chats preserved; zero native memory rows needed transfer | Odysseus personal-memory tools stay disabled until per-chat privacy and native API writer controls qualify |
| Everyday assistant and voice (11, 12) | Existing voice profile preserved; live streaming repository answer passed through canonical retrieval | Installed Odysseus recorder lacks the required continuous conversational loop; other-device spoken/continuous acceptance explicitly pending |
| Remote access (13) | Private Tailscale HTTPS to existing web servers, including read-only LAB monitoring; same server databases retain sessions | Full desktop control is separate; candidate interfaces remain on demand |

The first complete regression run passed 765 tests, skipped 43 and failed nine.
All nine failures passed in the subsequent native-runtime/recovery run (37 tests).
The final native stack/knowledge/monitor run passed 60 tests with one skip.
These are implementation tests, not evidence of broad local-model coding quality.
Ruff, documentation links/reference, public-source audit, wheel/sdist inspection,
fresh package installation and upgrade from the prior snapshot also passed.

The final Open WebUI repository stream returned the correct Codex approval role
in 11.81 seconds, with 2261 input and 62 output tokens. A native Odysseus chat
with canonical context supplied by the qualification harness returned in 14.56
seconds. It named Codex correctly but added an inaccurate explanation of scope
validation versus approval, so that answer was not accepted without correction.
This does not establish automatic retrieval or spoken-conversation parity.

## Ownership and data flow

Windows LAB retains contracts, admission, review, integration and native actions.
Native Ollama retains the existing model cache. Compose manages separate UI,
decision and optional coding containers with private application volumes.
Restricted OpenHands retains its networkless sandbox and trusted mailbox.

Application adapters use authenticated `/v1/actions` operations for scoped project
discovery/retrieval, immutable definition bundles, advisory route recommendations,
memory and pending action requests. No application endpoint grants approval,
integrates a candidate, starts an arbitrary process or dispatches a cloud request.
The existing project API continues to own isolated workspaces and exact-file edits.

`python -m localagentbridge.stack --settings PRIVATE_JSON serve` starts the native
adapter. The same operator CLI supports inventory, immutable definition export,
consistent memory backup/import, request inspection, exact approval and native
catalog execution. Keep the private JSON outside repositories and container access.

## Decision routing

Explicit `/docs`, `/skills` and `/status` commands bypass inference. Other requests
can use a pinned CPU jevos decision model. Only configured eligible IDs enter its
choice set. Unknown IDs, changed model health identity, timeouts and malformed or
low-confidence output return to the supervisor. Shadow mode records recommendations
without activating them. Initial thresholds are 0.90 confidence and 0.20 margin;
calibration against local cases is required before promotion. Scores grant no
permissions and never classify a contract as safe for execution.

Initial CPU classification took approximately 4.6–5.8 seconds on the checked
machine; the bounded request timeout is ten seconds. Definitions and context are
shortlisted deterministically before optional decision-model selection. Shadow
recommendations never discard retrieved evidence or activate a different worker.
The upstream default compiles prompt shapes while idle and exceeded the 2 GiB
container cap during observation. Background warm-up, batching and state caching
are disabled; decision inputs have a 2048-token server bound. Oversized or slow
requests fall back. These are supported flags in the
[pinned jev source](https://github.com/feder-cr/jev/blob/67c7846572c1a28562b4db77dee16ae3059d67f1/src/main.cpp).

Cloud fallback creates a local disclosure packet with destination, purpose and
exact content. Approval is digest-bound, expires and is single-use. There is no
automatic cloud dispatcher. Personal memory is never automatically forwarded.

## Shared knowledge and definitions

Maintained project documents and source remain authoritative. OpenWiki pages and
Open WebUI indexes are derived views. The existing registry, immutable snapshots,
source hashes, source scopes and stale-result refusal remain. Applications retrieve
through the same catalog instead of assuming a mounted folder is searchable.

The complete-bundle inventory records original IDs, versions, hashes, supporting
files and runtime compatibility. Platform connector skills remain supervisor-only
where required tools and credentials do not exist. Portable instruction bundles
do not grant executable permissions. A changed supporting file invalidates export.
Supporting text files can be requested only by their manifest-listed relative
paths. Large or binary assets require the operator's immutable bundle export.

## Memory

LAB's private `memory.sqlite3` owns durable personal memory. Each application keeps
its operational database and original chats. Local conversational clients have
account-scoped recall; coding clients have no memory capability. Direct remember,
correct and forget commands are handled by deterministic controls. Inferred
memories enter a review queue. Temporary and no-memory inputs are excluded.

Migration uses source IDs and hashes, preserves timestamps, reports conflicting
changes and retains deletion tombstones. Re-import cannot resurrect forgotten
memories. Consistent backups never overwrite an existing backup. Disabling native
writers is part of cutover; an adapter alone does not establish single ownership.
Odysseus's native memory feature and automatic extraction are disabled, but its
installed API does not enforce that UI feature flag for every write. It is
therefore not promoted and receives no personal-memory capability from LAB.

## Runtime and remote boundaries

The application inference gateway shares durable reservations with configured
companion stores. An interrupted request retains uncertain ownership rather than
claiming successful cancellation. It checks exact model identity and resident
competitors, bounds output and preserves native model settings. No automatic model
download, substitution, unload or budget increase occurs.

An operator can use `reconcile-inference --id ID --model MODEL --digest DIGEST`
after aborting the requesting application task. Recovery accepts only this
gateway's exact uncertain reservation, confirms native unload and absence from
the resident-model inventory, then releases ownership. It cannot release a
restricted LAB worker's reservation or replay a failed task.

OpenCode has an internal Docker network. Its small relay forwards only fixed
gateway paths; it cannot act as a general proxy. Project configuration, external
plugin/skill discovery and automatic downloads are disabled. Canonical definitions
come through the scoped adapter. There is no Docker socket or whole-drive mount.

Native action requests name an operator-authored catalog entry. Executables,
arguments, filesystem roots and privileges are fixed by that entry and bound into
the approval digest. Executable/file hashes are checked again at execution. File
copies cannot overwrite a destination; uncertain installation results are not
automatically retried. Elevated actions require interactive Windows approval.

Interfaces use loopback-published ports and private Tailscale HTTPS. The browser
monitor remains read-only; telemetry ingestion and approval APIs are not exposed
by remote monitoring. Session reconnection must attach to the existing server and
conversation, not start a second worker. Full desktop control is separate.

## Operator workflow

Keep deployment settings, tokens, histories and receipts in the private data root.
Use `scripts/stack_bootstrap.py --deployment ROOT` for the login/core bootstrap and
`scripts/stack_runtime.py --deployment ROOT status` to inspect its owned processes.
The latter supports `start`, `stop` and `widget`; stopping refuses an outstanding
inference reservation. Frozen manifests are verified before starting services.

The Open WebUI **LAB Shared Knowledge and Memory** entry provides `/projects`,
`/docs PROJECT question`, `/skills`, `/skills query`, `/skills-page OFFSET`,
`/skill ID`, `/status`, `/remember text`, `/recall words`, `/memories`, `/pending`,
`/correct ID REVISION text`, `/forget ID REVISION`, `/accept ID REVISION` and
`/reject ID REVISION`. These deterministic controls do not call a language model.
`/windows` lists scoped catalog entries; `/windows request ACTION_ID {parameters}`
creates a pending request, not an executed command.

Inspect a native request with the operator CLI, approve its exact digest, then
execute that request once. Neither application HTTP nor MCP exposes approval.
Cloud packets also require exact operator approval and have no automatic sender.
Linux container commands do not install or configure Windows software.

Use the private Compose environment and frozen Compose file with `--profile coding
up -d opencode` only for the reviewed pilot workspace. Stop `opencode` and
`coding-relay` when finished. They retain their operational volume. Do not change
the workspace mount to an authoritative checkout as a shortcut around project
task scoping and protected definition files.

The native widget launched and its automated Windows tests passed. Visual
inspection could not finish because application approval timed out; browser
automation was disabled. HTTP/HTTPS and monitor security checks passed. The
user explicitly left the separate other-device microphone/continuous-voice check
pending.

## Qualification and recovery

Open WebUI remains the everyday interface until a candidate passes repository
retrieval, permissions, memory and continuous-voice checks. OpenCode is an isolated
pilot until its task quality and tool loop pass independently. OpenHands remains
an on-demand bounded worker. Strata and OpenClaw remain inactive.

Record decisions, fallbacks, local provider tokens, total completion time, retries,
repair and independent outcomes. Cloud-token savings require equivalent accepted
tasks and attributable full supervision costs. Missing counters and baselines are
unknown, not zero. Local privacy can justify a slower accepted result.

Roll back application containers and frozen code independently from user data.
Never run two Open WebUI instances on one volume or restore an older database over
newer memories/chats. Preserve pending/uncertain jobs for explicit reconciliation.
