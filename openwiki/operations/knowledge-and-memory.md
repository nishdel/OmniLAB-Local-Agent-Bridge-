---
type: operations
title: "Synchronize documentation and maintain private memories"
description: "Standalone native Open WebUI knowledge sync, history recall and controlled memory with provenance, privacy boundaries and verification limits."
tags: [knowledge, memory, privacy, operations]
sources:
  - id: openwiki-source-a19532ac328f464d7550e97f
    resource: repo://knowledge-system/knowledge_memory.py
  - id: openwiki-source-ca623e58f8bbac412bbfa9e4
    resource: repo://knowledge-system/openwebui_filter.py
  - id: openwiki-source-6a134216e7e5d2da25b51248
    resource: repo://knowledge-system/sync_service.py
generated: { by: "codex", at: "2026-10-18T12:53:46.009Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-10-19T15:53:52.520Z
---

# Synchronize documentation and maintain private memories

Open WebUI owns the original saved chats and the active memory records. Maintained
Markdown owns project facts. The wiki explains them; private KBs are derived copies.
The documentation setup does not require OmniLAB to run.

```mermaid
flowchart TD
  D[Approved maintained docs and wiki] --> S[Complete scoped snapshot]
  S --> G[RAM and active-model admission]
  G --> O[Official oikb sync and native indexing]
  O --> C[Local deterministic Controls]
  H[Native saved chats] --> M[Metadata catch-up and review]
  M --> N[Native memories and source provenance]
  H --> C
  N --> C
  C -. separate approval and validation .-> P[Inactive Project Assistant]
```

## Daily actions

Select **Knowledge & Memory Controls**, then `/help`. `/docs question` returns at
most three relevant native passages with mapped page, source revision and scan
date. A scan date is not a test date. The worker must have a recent successful
scan and completed index. A stale index produces an explanation instead of a
substitute answer. The profile does not call a language model or host shell.

Use `/recall words` for bounded relevant native history/memory in a new chat.
`/memories` and native Settings → Personalization → Memory show active records.
Use `/pending`, `/accept CHAT_ID MESSAGE_ID`, `/reject CHAT_ID MESSAGE_ID`,
`/correct MEMORY_ID text`, `/forget MEMORY_ID`, or `/remember explicit statement`.
Choose an exact record for ambiguous corrections. Enable Memory before a new
Controls chat when wanted; native off/no-memory choices are respected.

## Automatic capture and correction

The worker checks changed visible message hashes without needing a successful
answer or model summarization. The original remains in the native database;
metadata contains IDs, hashes, review status and suppression records. Only narrow
explicit low-risk preferences auto-save. Ambiguous supported user statements
queue for review; questions and assistant suggestions do not become user facts.

Correction and deletion use native memories. Suppression prevents old managed
sources from being reimported. Controls assistant replies are derived displays,
excluded from subsequent history recall. Original chats and backups remain until
their separate deletion scope is chosen; this is not forensic erasure.

## Privacy and standalone boundaries

Temporary/no-memory chats, recognized secrets and hidden reasoning are excluded.
Personal records are denied to coding agents and cloud models by default. A
private Controls chat cannot be switched to an unapproved model; native clones
retain model-identity restrictions. Direct administrator/native API access remains
part of the application's trust boundary. Manually forwarding private text is a
separate disclosure.

The independent worker runs a cycle then waits 30 seconds. Indexing requires at
least 8 GiB available host RAM and no loaded Ollama model, with one upload at a
time. No model is unloaded to force admission. Memory metadata catch-up is cheap
and continues independently. The small already configured native embedding
component is used; there is no separate vector service or silent cloud fallback.

## Installation, failures and actual evidence

Follow [Open WebUI installation and rollback](../../docs/OPENWEBUI-KNOWLEDGE.md)
for version checks, consistent backup, private owner/config setup, native function
and skill registration, new project KBs and worker controls. `/status` separates
source scans, indexing and memory extraction. Missing sources never authorize
mass deletion. Rebuild derived checkpoints carefully after database restoration.

Native storage and fresh-process fixtures passed with network denied. Browser
failure/cancellation persistence, sourced generated answers and full indexing
mutation acceptance remain separately blocked/unverified. See the
[dated verification record](../../docs/KNOWLEDGE-SYSTEM.md#dated-implementation-checks-18-october-2026).

Wiki excerpts are withheld while generation is incomplete or recorded claim
evidence is stale. Canonical-document citations report the separate wiki state.
