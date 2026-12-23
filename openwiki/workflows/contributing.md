---
type: workflow
title: "Make a change and leave useful evidence"
description: "Make a change and leave useful evidence with maintained source references and explicit operational boundaries."
tags: [local, documentation]
sources:
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-61bd0087dcbd839983f839d3
    resource: repo://knowledge-system/skill_registry.py
  - id: openwiki-source-d0a3e0a562bf9618b0522155
    resource: repo://REPO-NOTES.md
  - id: openwiki-source-8963e00a520ba6fd54c2ab71
    resource: repo://REVIEW.md
generated: { by: "codex", at: "2026-10-19T15:24:37.535Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-10-19T15:53:52.520Z
---

# Make a change and leave useful evidence

Start from an isolated worktree. Keep the coordinating runtime and its environment
fixed while it owns jobs. Decide which of the three lanes suits the work and use
existing admission/permission checks. A local agent proposes a change; independent
review decides whether it is accepted. A model confidence score grants no rights.

## Documentation impact

Before closing a meaningful task, check whether behavior, architecture, terms,
operations, diagrams or test evidence changed. Update the affected maintained
records, then the corresponding OpenWiki pages through its lifecycle. Preserve
historical evidence dates and distinguish unreleased working-tree changes.

Record a project-only handoff with changes, decisions, tests, blockers, revision
and source references. `record_outcome.py` validates project scope, an explicit
review record and typed claims. Observed tests require execution time and evidence.
This is a workflow checkpoint; the CLI does not authenticate a reviewer or prove
all future tasks followed the instructions. Runtime authorization remains necessary.

## Reusable skills

`knowledge-system/skills/registry.json` is the reviewed instruction registry.
Discover only relevant bundles, check their hashes and compatible runtimes, and
export a selected version. The Codex adapter archives a managed version before
replacement and refuses unmanaged drift. Its rollback restores a verified prior
version. No tool permissions are granted by loading a skill. Memory correction is
restricted to the conversational runtime, not cloud project agents.

Raw session transcripts, private history and personal memories do not belong in
project outcomes. Use approved project evidence and keep deployment details private.

Read [contribution rules](../../AGENTS.md), [canonical workflow](../../docs/WORKFLOW.md),
and [testing](../testing/status.md).

## Drift and acceptance

The cheap watcher compares OpenWiki's recorded file evidence hashes and displays
stale claims for an explicit later update. It does not cover uncited source changes
or launch an agent. Before closing work, review documentation impact and record
classified facts, proposals and executed test evidence separately.

Native Open WebUI skills use their version-history API. Standalone OpenHands
parsed an instruction-only export through its installed SDK; this is loader
compatibility, not accepted execution or a permission grant. Read the
[shared registry notes](../../docs/KNOWLEDGE-SYSTEM.md#shared-skills-and-task-outcomes).

## Repository notes and explained reviews

Use [repository notes](../../REPO-NOTES.md) to find maintained authorities and
[the review contract](../../REVIEW.md) for correctness/security evidence,
plain-language before/after explanations, draft fix tasks and human integration
review. These instructions do not enable inference or expand runtime permissions.
Queued reviews remain blocked while the local reviewer is unqualified.

[Project workspace operations](../../docs/PROJECT-WORKSPACES.md) covers installation,
standalone start/stop, interface adapters, permissions, recovery and known gaps.
