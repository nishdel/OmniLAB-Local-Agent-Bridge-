---
type: operations
title: "Run, stop and recover the documentation paths"
description: "Run, stop and recover the documentation paths with maintained source references and explicit operational boundaries."
tags: [local, documentation]
sources:
  - id: openwiki-source-fe3b9af66c9ead52835306d2
    resource: repo://knowledge-system/catalog.py
  - id: openwiki-source-25a880a24de0f70297eb8ed6
    resource: repo://knowledge-system/service.py
generated: { by: "codex", at: "2026-10-18T12:46:23.776Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-10-19T15:53:52.520Z
---

# Run, stop and recover the documentation paths

## Local library

Run `Knowledge.ps1 start` from the tools checkout and open the printed loopback URL.
Use `status` to inspect the owned process, `scan` for an immediate approved-source
scan and `stop` for an owner-scoped stop request. This launcher does not start
OmniLAB, Docker, Ollama or inference. Reload an open page after a source correction.

The worker hashes the explicit source scope. An unavailable root, sentinel,
required directory or failed/empty scan is an error, not a command to delete all
remote documents. Last complete snapshots remain available for recovery, while
active lookup rejects an unavailable source. Each source uses a SQLite lock;
process death releases it. Atomic pointers prevent publishing a partial snapshot.

The snapshot store has a 256 MiB capacity guard, individual Markdown files a
512 KiB limit, and bounded lookup returns at most eight passages. A capacity or
integrity error requires review. It must not silently drop original conversations.

## Wiki recovery

Use the official begin operation to resume an interrupted wiki queue. Finish only
after each assigned page and its claims are durable. Use update for later source
changes. Keep manual INSTRUCTIONS content and inspect managed AGENTS changes.
Do not edit generated sidecars or run state to fabricate a successful finish.

The native graph viewer is an independent owned process and stops with Ctrl+C.
The library uses local assets; native 0.7.2 viewing has a CDN dependency. Neither
path needs OmniLAB or a language model to display existing documentation.

## Rollback and private data

Stop the relevant owned worker before restoring reviewed source backups. Preserve
later unrelated edits. Derived snapshots can be rebuilt from their approved
originals. Keep chat databases and Docker volumes in their existing locations.
Original chat backup/restore and memory deletion require their own scoped native
procedures; a source-file restore is not proof of database recovery or erasure.

See [OpenWiki setup/removal](../../docs/OPENWIKI-SETUP.md),
[canonical runtime recovery](../../docs/RECOVERY.md), and [testing limits](../testing/status.md).

## Independent synchronization worker

Use `Knowledge.ps1 sync-start`, `sync-status`, and `sync-stop` separately from the
viewer. The worker catches up after downtime, defers indexing below 8 GiB free
host RAM or while an Ollama model is loaded, and processes one upload at a time.
Complete file processing and citation mapping are required before an index is
reported current. Stale/unavailable sources retain their prior data while active
retrieval is disabled. The native Controls `/status` command shows memory queue
state independently of indexing.

For chat backup/restore use the [native operations guide](../../docs/OPENWEBUI-KNOWLEDGE.md#rollback).
An isolated backup restore does not authorize replacing the live database. Retain
originals and suppression records according to the explicit deletion scope.
