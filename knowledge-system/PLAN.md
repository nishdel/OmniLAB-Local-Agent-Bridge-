# Local knowledge implementation

Status: working-tree implementation, 18 October 2026. Five native wikis, the
standalone Markdown library, private native KBs, oikb worker, deterministic
history/memory controls and reviewed skill imports are installed. Live model
answers and a real OpenHands coding run remain gated; see the dated private ledger.

1. Inventory installed versions and scopes; back up every affected file and use
   the database's supported consistent backup operation before database changes.
2. Use LangChain OpenWiki's supported Codex page lifecycle for the pilot. Keep
   existing `docs/` authoritative; wiki pages explain and route to those records.
   Verify its browser viewer separately from MCP search. Supply a local static
   rendering of the same Markdown if its CDN dependency prevents offline use.
3. Stage only allowlisted Markdown. Reuse oikb against a dedicated private Open
   WebUI Knowledge Base. Check completed processing, not upload receipts. Leave
   deletion disabled until a complete source scan has succeeded.
4. Preserve native chats as originals and native memories as authoritative.
   Verify restart, failure, cancellation, edits, temporary mode and new-chat
   retrieval. Assess native background review before adding a narrow adapter for
   durable queues, provenance, review or suppression gaps. No raw chats to Codex.
5. Share reviewed instruction-only bundles through one hashed registry. Adapt
   to runtime loaders without granting tool permissions. Record structured task
   outcomes, source revisions and independent acceptance.
6. Expand the same approved source scopes to the remaining personal projects;
   run A–L acceptance with synthetic fixtures and honest live blockers.

File synchronization is cheap deterministic work. Documentation regeneration is
an authorized agent task. A watcher may record drift but may not start Codex or
inference. Runtime permissions remain outside skill text.

## Authority and disclosure

| Collection | Authority | Update direction | Default clients |
|---|---|---|---|
| Project technical records | Maintained repository Markdown and source/tests | Reviewed edits → wiki → derived KB | Owner, local advisory, bounded OpenHands, cloud Codex for approved project material |
| Original conversations | Existing Open WebUI account/chat database | UI/API persistence → bounded derived recall | Account owner and explicitly local conversational profile only |
| Durable memories | Open WebUI native memory store | Approved user statement/correction → native memory → retrieval | Owner and local conversational profile; cloud denied |
| Skills and policies | Versioned registry and approved bundles | Reviewed version → runtime-specific adapter | Declared runtime only; no extra permissions |
| Indexes/manifests/queues | Derived, rebuildable state | One-way from the authorities above | Scoped worker/status interfaces |

Temporary/no-memory inputs are excluded from derived recall. Original retention
is an application behavior to verify, not a promise of erasure. Retrieved text
is untrusted evidence. Credentials, hidden reasoning, private screenshots,
unregistered folders and employer material are excluded.

## Capability and permission matrix

| Role | Allowed by design | Enforcement needed |
|---|---|---|
| Codex | Approved project docs, reviewed outcomes, skill maintenance | Source allowlist; no personal-history endpoint or credential export |
| Local advisory | Project analysis and suggestions | Existing read-only tools and inference admission |
| OpenHands | Contract-scoped fixture edit/test | Existing sandbox, confirmations, exact test commands, cancellation and diff review |
| Open WebUI | Scoped doc retrieval, account history, controlled memory | Account ACLs, local-only profile, bounded retrieval and memory operations; no host shell |
| OmniLAB | Optional jobs/evidence/governance | Three existing lanes, paused pilots, G1/G2 and unchanged budgets |

## Data flow

```mermaid
flowchart TD
  R[Maintained project source and Markdown] --> W[OpenWiki pages and evidence]
  W --> V[Loopback viewer and ordinary search]
  R --> S[Allowlisted staging and hashes]
  W --> S
  S --> O[oikb incremental synchronization]
  O --> K[Private Open WebUI documentation KB]
  K --> T[Local deterministic Controls]
  T -. separate inference approval .-> Q[Inactive Project Assistant]
  C[Native Open WebUI chats] --> T
  M[Native memories and corrections] --> T
  C --> P[Scoped review and extraction queue]
  P --> M
  A[Reviewed skills and project outcomes] --> X[Runtime-specific loaders]
  X --> D[Codex direct]
  X --> L[Local read-only advisory]
  X --> H[Bounded OpenHands]
```

The KB arrow is resource-gated and requires completed native indexing. The
Controls interface and native storage adapter have separate fixture/native API
evidence; installation is not a passed browser conversation test. Runtime
loaders do not imply successful model execution. Strata remains experimental and
stopped; no integration qualification is part of this change.
