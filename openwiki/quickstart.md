---
type: guide
title: "Start here: your local project documentation"
description: "Start here: your local project documentation with maintained source references and explicit operational boundaries."
tags: [local, documentation]
sources:
  - id: openwiki-source-54797c0ae0b38b6a44ea6717
    resource: repo://docs/OPENWIKI-SETUP.md
  - id: openwiki-source-f16c08337d7f73609dd16d80
    resource: repo://knowledge-system/START-HERE.md
  - id: openwiki-source-d0a3e0a562bf9618b0522155
    resource: repo://REPO-NOTES.md
  - id: openwiki-source-8963e00a520ba6fd54c2ab71
    resource: repo://REVIEW.md
generated: { by: "codex", at: "2026-10-19T15:24:37.535Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-10-19T15:53:52.520Z
---

# Start here: your local project documentation

This wiki explains OmniLAB / LocalAgentBridge and its local documentation setup.
It helps you find the maintained source records without learning the whole codebase
first. Read status labels: implemented code, dated tests, blocked work and proposals
mean different things. Private deployment details and conversations are excluded.

## Choose what you need

| Your task | Start with |
|---|---|
| Understand the components and three agent lanes | [System architecture](architecture/system.md) |
| Decode unfamiliar terms | [Glossary](concepts/glossary.md) |
| Install the documentation tools | [Documentation setup](operations/documentation-setup.md) |
| Set up a different personal project | [New project procedure](../docs/OPENWIKI-SETUP.md#add-a-new-personal-project) |
| Browse without OmniLAB or a model | [Standalone viewing](operations/documentation-setup.md#standalone-viewing-and-authoring) |
| Make a code change and record what happened | [Contribution workflow](workflows/contributing.md) |
| Stop a worker, recover or roll back | [Operations and recovery](operations/recovery.md) |
| Decide what is actually verified | [Tests and limitations](testing/status.md) |

## What remains authoritative

The [maintained architecture](../docs/ARCHITECTURE.md),
[decision records](../docs/DECISIONS.md) and [workflow](../docs/WORKFLOW.md) remain
the technical records. This wiki routes and explains; correct the maintained
source and then update the affected wiki claims. Open WebUI KBs are derived copies,
not another place to independently edit the architecture.

Existing wiki pages can be browsed without inference. OpenWiki generation uses the
authorized Codex session; direct standalone generation needs its own provider
configuration. The local library's file watcher never launches a model or paid
agent session. Open WebUI history/memory and sourced Q&A have separate integration
and acceptance evidence; a working wiki alone does not establish those features.

## Ask about documents and manage memory

The independent Open WebUI **Knowledge & Memory Controls** interface supplies
local document excerpts, bounded history recall and native memory review. Start
with [knowledge and memory operations](operations/knowledge-and-memory.md).
The separate Project Assistant remains inactive pending inference approval.
Installation is not a successful end-to-end conversation test.

## Repository notes and explained reviews

Use [repository notes](../REPO-NOTES.md) to find maintained authorities and
[the review contract](../REVIEW.md) for correctness/security evidence,
plain-language before/after explanations, draft fix tasks and human integration
review. These instructions do not enable inference or expand runtime permissions.
Queued reviews remain blocked while the local reviewer is unqualified.

[Project workspace operations](../docs/PROJECT-WORKSPACES.md) covers installation,
standalone start/stop, interface adapters, permissions, recovery and known gaps.
