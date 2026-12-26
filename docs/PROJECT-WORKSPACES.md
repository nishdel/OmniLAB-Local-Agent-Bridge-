# Project workspaces, repository notes and reviews

Status: working-tree implementation, 19 October 2026. This adds a small scoped
adapter to the existing task contracts and durable CompanionStore. It does not
replace OmniLAB or introduce another inference framework.

## What the pieces do

`REPO-NOTES.md` routes to maintained project records. `AGENTS.md` sets contributor
rules. `REVIEW.md` describes the review evidence and human decision. OpenWiki
explains these sources; Open WebUI's project KBs remain derived copies.

The approach borrows useful concepts from [Devin repository notes](https://docs.devin.ai/work-with-devin/deepwiki),
[code review](https://docs.devin.ai/work-with-devin/devin-review) and
[security review](https://docs.devin.ai/work-with-devin/security-swarm): concise
repository guidance, explained findings, threat narratives and reviewed lessons.
No Devin account, subscription, service or proprietary prompt is imported.

```mermaid
flowchart TD
  U[Originating user interface] --> A[Authenticated scoped adapter]
  D[Approved project source] --> W[Isolated task checkout]
  A --> W
  W --> C[Exact candidate and plain-language explanation]
  C --> Q[Durable correctness and security review requests]
  Q --> G[Existing live approval and qualification gates]
  G -. blocked until qualified .-> R[Read-only local review]
  R --> F[Draft fix tasks in originating interface]
  C --> H[Human reviews explained diff]
  H -. qualified reviews and exact confirmation .-> I[Backed-up original-file integration]
```

The service binds only to `127.0.0.1:4372`. Each interface has a distinct bearer
credential. Native wrappers bind the session outside model tool arguments.
Task reads and writes check interface/session ownership and the current source
collection's client scope. No private chat history is served by these tools.
Returned repository text is untrusted input. A project approved for cloud Codex
is an explicit external-disclosure scope; local storage does not make it private
from that client.

## Install and start independently

Use the already pinned Python environment described in
[knowledge setup](KNOWLEDGE-SYSTEM.md). `project_operator.py setup` creates private
service configuration and per-interface credentials under `knowledge-system/.local`.
It preserves an existing configuration. Review exact roots and clients in the
private registry first. No broad disk discovery or automatic enrollment occurs.

From `knowledge-system`, run `ProjectTasks.ps1 setup`, then `ProjectTasks.ps1 start`.
Use `ProjectTasks.ps1 status` and `ProjectTasks.ps1 stop`. Start/stop does not run
inference, stop other applications, or change Docker volumes. A process-held
SQLite lease excludes duplicate workers; bounded in-flight file operations
finish before shutdown. No Windows startup task is installed.

The service needs neither OmniLAB's controller nor a model. Open WebUI needs its
normal container; OpenHands needs its own normal runtime. Ollama is a provider,
not a filesystem-permission or skills runtime. Strata remains compatibility-only:
no startup, certification or integration is supplied by these adapters.

## Use from each interface

Open WebUI has a separate **Project Workspaces & Reviews** deterministic Pipe.
Select it, save a normal chat, then use `/help` or `/projects`. `/project` accepts
the documented JSON actions and returns results to that chat. `knowledge` reads
bounded project evidence; `create` requires a project, objective, explicit file
list and fresh UUID. `read` returns the current file hash; `edit` requires that
hash. `complete` requires what, why, before_after, tests and risks. `diff` shows
the explanation, diff and candidate hash. `status` shows reviews and draft fixes;
`choose_fix` selects a draft without starting execution; `cancel` prevents edits.
This deterministic interface does not claim natural-language autonomous coding.

Codex and OpenHands use `project_mcp.py` over native stdio MCP with a private
`--config` client file. Tools list projects, read evidence, create/read/edit a
task, finish, inspect, cancel and select a draft fix. There is no approval,
integration, review-import or shell tool. Codex uses `CODEX_THREAD_ID` when
available; otherwise specify a saved `--session` UUID. A new random process
session cannot resume an earlier session's tasks. For OpenHands, the prepared
adapter is independently discoverable by the installed SDK; activation in an
inference profile remains separate and must preserve all live limits. Native
conversation-session binding on MCP restart is not yet qualified.

## Checkout and permission boundaries

Git projects receive a detached `--no-checkout` worktree populated with the
filtered current source snapshot, including existing dirty text files. No commit
is made. Non-Git projects receive a bounded source copy. Clients receive only RPC
operations, not the worktree path or `.git` access. Unsupported binary files,
private/generated directories, credentials and links are excluded. Source
budgets are 5,000 text files, 16 MiB total and 512 KiB per file; larger projects
need a reviewed narrower root. This is a text editing boundary, not a complete
binary build environment. Runtime policy also protects governance/skill files.

Only 1–40 explicitly declared files can change. Stale hashes, path escapes,
symlinks/junctions, undeclared edits and secret-shaped text fail closed. A
complete scan is required to publish the initial snapshot. Original repository
files remain untouched until a separate trusted integration operation.

There is deliberately no arbitrary test-command endpoint. Existing approved
OpenHands workspace/sandbox test mechanisms remain the execution boundary;
tests cannot be enabled merely by loading a skill. The model-driven fixture edit
and cancellation tests still require live inference approval.

## Reviews and integration

Task completion durably records two candidate-bound requests, even while models
are unavailable. The request contains the explained diff, revision, scope,
evidence rules and existing output/retry limits. Large diffs are explicitly
marked truncated and require splitting before a complete review. There is no
background paid session, silent cloud fallback or unbounded agent loop.

`reviewer-candidates.json` records exact installed model identities, no selected
winner and `live_inference_approved: false`. Qualification and automatic live
dispatch remain BLOCKED; synthetic review imports are restricted to fixture
stores. The production review-import/dispatch path is intentionally not enabled
before the existing lane's qualification is resolved. Do not interpret a queued
review as a completed review or activate a fixture receipt in production.

Findings produce deduplicated draft fix tasks in the originating interface.
Corrections invalidate the previous candidate. Recurring confirmed real findings
can be proposed as lessons; promotion is never automatic. No fixture finding
can become a durable production lesson.

The owner console is the integration fallback; native in-chat human approval
has not been connected. After qualified review support is enabled, the owner can
run `project_operator.py integrate --task ID --candidate HASH` in an interactive
console. It shows the explanation/diff and requires the exact `APPLY HASH` text.
The service exposes no equivalent API. It rechecks the candidate, original
revision, file hashes and both reviews, then backs up originals before writes.
No Git commit, push or merge occurs. Production integration currently fails
closed while qualified reviews are unavailable.

## Recovery and limits

Task state, review requests and receipts live in an isolated paused CompanionStore,
separate from OmniLAB's active ledger. Restarts preserve them. An unavailable
source never means that its tasks should be deleted. Concurrent original edits
cause conflict, rather than overwrite. An interrupted integration leaves a
durable `integrating` or `integration_uncertain` state and a per-file backup;
inspect actual files against its manifest before restoring them. Do not blindly
roll back over newer user edits. This is not a filesystem transaction across
all files and cannot prevent an unrelated editor racing the final replace.

Stop the adapter to disable access; remove only its managed MCP/function entries
to uninstall. Preserve task state and backups. Credentials are private local
files; filesystem access controls are not encryption. No account-wide encryption
changes are made. Protect private configuration before sharing repository files.

See the private deployment handoff for actual versions, tests, entry points,
installation receipts, permission gaps and rollback paths. Installation or SDK
discovery does not establish a successful local-model coding run.

## Enrollment and on-demand skills

The private registry must explicitly set `project_access: true` and approve the
client (`owner`, `openhands` or `cloud-codex`) before a task can be created.
An existing narrower `source_access.files` allowlist remains in force alongside
the approved document filenames. Adding documentation alone does not grant code
write access. The `project_skills` and `project_skill_read` MCP tools discover and
load one compatible hash-verified bundle at a time; Open WebUI Controls uses the
`skills` and `skill` project actions. Memory-correction instructions are not
exposed to coding clients. None of these operations grants shell access.

`project_outcomes` (Open WebUI action `outcomes`) reads only the separate approved
project-outcome collection. It refreshes its cheap file snapshot on demand and
returns at most three relevant excerpts. Preserve the report's classified facts,
proposals and test dates. It cannot read raw Codex sessions, private chats or
personal memories, and it does not make a local agent's unreviewed report trusted.
