# Local-first status — 2026-10-29

This development candidate uses a fresh worktree from the recorded main revision.
Existing dirty knowledge/handoff and FreeCAD work was checkpointed separately.
The accepted worker and original configurations were preserved. This is not a
release or blanket model/runtime qualification.

The subsequent [small-task retest](benchmarks/2026-10-29-small-task-retest.md)
preflighted a 32-call, 8-repair, one-attempt, 60-minute experimental profile with
the same 64K context. Its first live local request hit the existing sustained RAM
stop before a complete response. The series halted; no additional local success
or token saving is claimed. The original profile below remains unchanged.

## Inventory and gap analysis

| Component | Observed status | Decision |
|---|---|---|
| Codex | 0.163.0-alpha.10.2 installed | Retain planning, direct implementation and final acceptance |
| OmniLab | Frozen 0.5.0.dev0 worker; nine terminal jobs, eight runs, no active reservation at inspection | Reuse contracts, worker, checkpoints and gates; no new planner |
| Browser monitor | Previously absent; existing port handled OTLP | Add static UI/read-only views to the same listener |
| Native views | Tk widget starts in tray; companion window found, visual inspection permission timed out | Preserve; add immediate-show option, do not claim human verification |
| Telemetry | Durable local/cloud counters exist; old bindings use named accounting runs | Fix attribution, add scoped views, capacity limits and explicit coverage |
| OpenHands | SDK 1.53.0; generated tool-roundtrip probe accepted on the current runtime | Retain restricted agent loop; task qualification remains separate |
| Ollama | 0.40.11; user-authorized Qwen27 compatibility requalification passed | Exact isolated binding and evidence; original production config preserved |
| Docker | Client/server 29.6.2; started under bounded requalification authorization | Existing exact SDK image reused; no download |
| OpenCode | Not found on inspected PATH | Optional; not installed or made mandatory |
| Odysseus | Existing native installation at commit `934d23c0be29c9721385f34565c0ae2cbd60da04`; status reports stopped | Preserve independently; no OmniLab integration |
| Strata | Installed patched 0.1.43, disabled; live supervision/resource/cancellation blockers | Remain optional and disabled; no demonstrated Qwen benefit |
| Knowledge/Open WebUI | Existing library restored at loopback 4371; WebUI 0.12.3 restored at loopback 3000; four approved documents indexed with cited retrieval verified | Existing stores reused; conversational inference and personal-memory acceptance remain gated |

Initial hardware snapshot: 12 GiB RTX 3060, driver 560.94, approximately 22.6 GiB
free RAM. This is not future resource admission. The accepted Qwen27 profile
retains 65,536 context, 1,536 output, 28 GPU layers, draft 4 and thinking off.
Limits remain one inference, 8 requests, 2 repair cycles, 2 attempts, no transport
retries, 30-minute attempts and 15-second tests. Containers retain 2 GiB/no swap,
2 CPUs and 128 PIDs; host memory/GPU stop thresholds remain unchanged.

```mermaid
flowchart TD
  U[User] --> C[Codex: plan, divide, review, integrate]
  C --> D[Direct Codex implementation]
  C --> L[OmniLab: contracts, budgets, durable jobs]
  L --> H[Qualified restricted OpenHands SDK]
  H --> M[Trusted mailbox and resource guards]
  M --> Q[Exact qualified Ollama model and runtime]
  Q --> H
  H --> E[Diff, tests, receipts and checkpoints]
  E --> C
  E --> S[(Existing SQLite stores)]
  C --> T[Scoped cloud counter collector]
  T --> S
  S --> B[Browser monitor and native views]
  L -. optional advisory .-> Q
  M -. blocked qualification .-> X[Optional Strata inference provider]
```

Strata is an inference provider in this implementation, not a third coding agent.
Its installed Flash-Next Coder IQ1_M target differs from dense Ollama Qwen27.
Comparing these measures configurations, not Strata's isolated benefit. Matched
supported artifacts, context/tools and acceptance remain prerequisites; see
[standalone qualification](STRATA-STANDALONE.md).

## Capability and permission boundaries

| Component | Responsibility | Access and acceptance boundary |
|---|---|---|
| Codex | Requirements, task division, routing, review and integration | May implement directly; explicitly approves a bounded contract and exact candidate |
| OmniLab | Deterministic admission, dispatch, budgets, durable state and evidence | No second high-level planner; cannot expand model, tool, file or retry permissions |
| Restricted OpenHands SDK | Inspect, edit, test and revise | Only declared UTF-8 paths and exact authorized test commands in a networkless container |
| Ollama/Qwen | Produce local responses for the accepted runtime profile | Trusted mailbox; exact model/runtime checks, one reservation and host resource stops |
| Monitor | Display activity, history, counters and outcomes | Loopback read-only UI; no worker, inference, review or integration controls |
| Project knowledge | Maintained docs, reviewed outcomes, cited derived views | Explicit project documents only; personal histories and employer data remain excluded |
| Open WebUI | Existing conversational/history/memory interface | Separate native owner and inference gates; project documentation does not authorize personal-memory export |
| Strata | Optional alternative inference engine | Disabled until compatible artifacts, ownership, resource and cancellation behavior pass qualification |

Task execution success, protected-test success, independent acceptance and actual
integration are separate states. A test can miss a requirement. Supervisor review
must examine the diff and acceptance coverage; a model's summary cannot accept
its own work. The original configuration and accepted worker are preserved, and
the private current-runtime configuration must retain exact-contract approval
until broader task qualification is justified by evidence.

## Evidence and recommendations

The browser renders real historical jobs and opens task detail. Automated checks
cover scoped history, missing/zero counters, stream reconciliation, HTTP boundary
checks, duplicate ownership, capacity failure and stop/restart. Source regression
was **698 passed, 42 skipped** before the final follow-ups;
the final configuration, monitor, telemetry, receipt and benchmark set was
**101 passed, 1 skipped** and overlaps that suite. Skips include
private Strata assets and Windows symlink privilege, not accepted live tests.
Controlled-provider execution tests are not fresh local-model observations.

Seven of nine historical attempts succeeded and were reviewed accepted; one
failed and one was cancelled. This selected history does not establish general
reliability or end-to-end savings. The new generated compatibility probe passed
in 362 seconds: 4 requests, 24,856 input and 335 output tokens, exact runtime
settings verified, protected baseline failed and candidate passed. Codex accepted
the exact patch without repair. Its shared cloud-supervision cost is unavailable.
Ten repository trials across three tasks used fresh dedicated Codex sessions,
isolated worktrees and exact contract approvals. Direct Codex accepted 5/5;
hybrid accepted 1/5, including retained infrastructure/context failures. The
single accepted matched pair used 189,622 cloud tokens directly and 1,734,064
through local delegation, including approval-review sessions: about 9.1 times
as many. These are small operational samples, not a general Qwen quality ranking.
No category-wide qualification, cloud-token saving or monetary saving is justified.

The first real repository change on the new runtime is accepted: Qwen implemented
strict token-counter validation, passed protected acceptance, and its exact patch
was independently reviewed and integrated without Codex repair. Six local
requests used 71,511 input and 540 output tokens. The surrounding telemetry,
monitor and receipt regression set passed **36 tests** after integration. This
is measured local implementation; its first matched comparison used more cloud
supervision tokens than direct Codex. See the comparison report for the complete
session and approval-review accounting; do not describe those local tokens as saved.

Retain one controller, direct task contracts, optional advisory, the restricted
SDK, existing stores and shared knowledge. No compulsory advisory call, extra
planner, queue, web service or knowledge database is needed. Keep Strata optional
and disabled; lack of benchmark evidence alone does not justify deleting its
working components or history. OpenCode, Odysseus and OpenClaw have no demonstrated
unmet role here. No new optional tool was installed; the existing Odysseus
installation was inspected and preserved. The capability review appears below.
Open WebUI's live inference and personal-memory acceptance retain their separate gates.

## Documentation and conversational interface

The existing project library serves current maintained documents alongside the
preserved historical OpenWiki output. Four explicitly registered candidate files
are copied as hashed snapshots into a dedicated owner-only Open WebUI collection.
Native indexing, exact-identifier lookup and semantic retrieval returned verified
source mappings. Provenance includes path, revision, scan time and SHA-256;
retrieval is not evidence that a generative answer is correct. The original wiki
was not regenerated or silently relabelled as the new architecture.

Open WebUI uses the same installed image, account and volume. Its former broad
port binding was replaced with `127.0.0.1:3000`; a consistent SQLite backup and the
stopped original container remain available for recovery. Offline mode prevents
automatic model/update downloads; it is not an outbound network firewall. No new
model, package, personal chat, memory export or employer data was introduced.

Project synchronization is an explicit on-demand command using the existing
catalog and oikb adapters. Its source freshness lease expires after 120 seconds;
re-run the documented project-only sync before queries. A stale lease refuses
retrieval. The broader memory-scanning sync worker was not activated. Ordinary
library browsing needs no model and follows the existing document watcher.
Live conversational Q&A, persistent-memory round trips and native widget visual
acceptance remain unverified; the browser dashboard and cited retrieval are the
verified interfaces. Host-specific launch, stop and rollback instructions are
in the private `data/modernization-20261029/START-HERE.md` handover.

See [monitor operations](BROWSER-MONITOR.md),
[comparison status](benchmarks/2026-10-29-local-first.md) and
[implementation boundaries](SELECTIVE-EXECUTION.md).

## Optional tools: evidence-based disposition

The following capability review was checked against upstream documentation on
2026-10-29. Published capability is not live qualification on this computer.
No optional package, image, model or integration was installed for this review.

| Tool | Supported role and local compatibility | Operational cost and decision |
|---|---|---|
| OpenHands | Existing SDK 1.53.0 performs real edit/test loops through the restricted mailbox; the separate Canvas 1.27.1 container is installed and stopped. The [upstream SDK](https://github.com/OpenHands/software-agent-sdk) is independently usable. | Reuse the pinned image and existing safety adapter. Independent application operation does not inherit OmniLab qualification; no new service is necessary. |
| OpenCode | [Local Ollama providers](https://opencode.ai/docs/providers/#ollama), file edits, tools and [permission rules](https://opencode.ai/docs/permissions/) are supported. Most upstream permissions default to allow. | A separately pinned install, explicit filesystem/command policy and validated container isolation would be required here. No installed qualified path or measured advantage was found; keep optional, not mandatory. |
| Strata | Alternative inference engine, not an implementation agent. Its [model guide](https://github.com/Niko1221/Strata/blob/main/docs/MODELS.md) describes Flash-Next expert/offload configurations, distinct from this dense Qwen27 model. | Installed patched 0.1.43 and target artifacts remain preserved. Upstream fit/speed claims for newer versions or different RAM are not this host's acceptance. Required ownership, cancellation, context parity and memory-fit evidence are missing. Retain optional and disabled. |
| Odysseus | Existing standalone native installation; [upstream](https://github.com/odysseus-dev/odysseus) offers chat, agents, tools, files, shell, memory and Docker deployment. | Overlaps Open WebUI and agent supervision. Repository/tool permissions, local model behavior and resource admission have not been qualified for this workflow. Preserve standalone; do not connect personal memory or shell tools to OmniLab. |
| OpenClaw | [Local model connections](https://docs.openclaw.ai/gateway/local-models) and [Docker tool sandboxing](https://docs.openclaw.ai/sandboxing) are supported; sandboxing is optional and off by default. | Adds another gateway, agent policy, credential and messaging surface. No concrete unmet need or reliability evidence justifies that maintenance here. Not installed or activated. |

Keep Codex, the restricted OpenHands/Ollama path, the existing stores, one monitor,
and the existing documentation/conversation tools. Simplify by making advisory
optional, using direct contracts, and avoiding repeated cloud polling where a
durable worker can wait locally. A future event-driven handoff should be measured
with full review cost before claiming savings. Remove no installed component or
historical evidence merely because this initial comparison is negative.

## Chat history import and memory limits

Open WebUI's current [import documentation](https://docs.openwebui.com/features/chat-conversations/data-controls/import-export/)
describes native JSON arrays and ChatGPT conversation arrays detected by a
`mapping` field. Re-import creates new chat IDs and can duplicate history. This
is format support, not a verified import into the installed 0.12.3 account.
The ChatGPT [data-export procedure](https://help.openai.com/en/articles/7260999-exporting-your-chatgpt-history-and-data)
and [memory documentation](https://help.openai.com/en/articles/8590148-memory-in-chatgpt)
do not establish a complete portable memory database; a memory summary is not
everything the product may reference. No personal export was requested, read,
imported, copied into project knowledge, or supplied to coding agents. Any later
import needs user-selected data, a private destination and a duplication/recovery
check. Employer-confidential records remain outside this personal system.
