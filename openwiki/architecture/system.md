---
type: architecture
title: "How the components fit together"
description: "How the components fit together with maintained source references and explicit operational boundaries."
tags: [local, documentation]
verified:
  - by: openwiki/0.7.2
    at: 2026-10-19T15:53:52.520Z
sources:
  - id: openwiki-source-5b9a638a7ae319876bbe900e
    resource: repo://docs/WORKFLOW.md
  - id: openwiki-source-1a93300fe5717435337fd3c5
    resource: repo://knowledge-system/PLAN.md
generated: { by: "codex", at: "2026-10-18T12:46:23.776Z" }
---

# How the components fit together

OmniLAB coordinates durable local jobs and review. It is optional for browsing this
project's documentation. Codex supervises authorized changes, local advisory
models provide suggestions, and OpenHands executes only a bounded implementation
contract. A provider is the inference endpoint; an agent role describes responsibility.

## Three independent lanes

```mermaid
flowchart LR
  U[Owner request] --> C[Codex direct review and maintenance]
  U --> L[OmniLAB optional coordination]
  L --> A[Read-only local advisory]
  A --> O[Approved Ollama endpoint]
  L --> H[Bounded OpenHands execution]
  H --> O
  H --> R[Tests and independent diff review]
  R --> C
```

Local advice does not require OpenHands. Sharing a skill does not grant a tool,
permission or equal model reliability. Existing resource admission, cancellation,
confirmations and independent review remain the execution boundary.

## Documentation and private knowledge

```mermaid
flowchart TD
  S[Maintained repository source and Markdown] --> W[OpenWiki pages and source claims]
  S --> V[Scoped snapshots and browser library]
  W --> V
  V -. configured separately .-> K[Open WebUI derived documentation KB]
  K -. retrieval .-> Q[Local Project Assistant]
  C[Private native conversation database] -. account scope .-> Q
  M[Native durable memory] -. bounded recall .-> Q
```

Solid documentation arrows are local file operations. Dashed Open WebUI paths
require their own configuration and acceptance; the diagram alone is no proof.
Conversation history, memories, skills and derived indexes are distinct logical
collections. Project agents receive approved project records; personal history
is not automatically disclosed to cloud Codex.

Strata is a separate experimental standalone path. Its existing qualification
record is evidence of its status, not authorization to start or integrate it.

Read [canonical architecture](../../docs/ARCHITECTURE.md),
[execution workflow](../../docs/WORKFLOW.md), and
[knowledge authorities](../../knowledge-system/PLAN.md). Continue with
[operating and recovering](../operations/recovery.md).

## Current integration boundary

The separate oikb worker now connects complete approved snapshots to dedicated
private native KBs, subject to RAM and active-model admission. Deterministic
Controls accesses only the authenticated owner's native history and memories;
its metadata ledger contains IDs, hashes and suppression state. The inference
profile remains inactive. See [data flow and authority](../../knowledge-system/PLAN.md)
and [daily knowledge operations](../operations/knowledge-and-memory.md).
