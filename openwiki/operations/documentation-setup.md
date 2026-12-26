---
type: operations
title: "Install documentation tools and add a project"
description: "Install documentation tools and add a project with maintained source references and explicit operational boundaries."
tags: [local, documentation]
sources:
  - id: openwiki-source-acd3fa3f7a80370703e535af
    resource: repo://knowledge-system/install-openwiki.mjs
  - id: openwiki-source-e1fc1c48139688616df4297b
    resource: repo://knowledge-system/openwiki-host.mjs
  - id: openwiki-source-d0a3e0a562bf9618b0522155
    resource: repo://REPO-NOTES.md
  - id: openwiki-source-8963e00a520ba6fd54c2ab71
    resource: repo://REVIEW.md
generated: { by: "codex", at: "2026-10-19T15:24:37.535Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-10-19T15:53:52.520Z
---

# Install documentation tools and add a project

The full maintained procedure is [OpenWiki setup](../../docs/OPENWIKI-SETUP.md).
This page explains the choices and routes you to the exact commands.

## Separate installation

OpenWiki 0.7.2 lives in `knowledge-system/tools/openwiki`, separate from both the
coordinating Python runtime and the fallback viewer dependencies. Its package lock
pins the resolved npm tree. Use the existing supported Node installation. Do not
upgrade existing applications to satisfy one optional peer dependency.

The project installer uses OpenWiki's own managed install transaction. A small,
version-checked adapter supplies the explicit local Node launcher because the
upstream command assumes a global `openwiki` executable. It creates a project
skill and MCP configuration, preserving manual rules and ownership receipts.

Before starting the MCP server, `openwiki-host.mjs` redirects private state to the
data-drive `.local/openwiki-state` directory and disables optional telemetry and
LangSmith/LangChain tracing. This entry point is an MCP server, not a model agent.

## Standalone viewing and authoring

`OpenWiki.ps1 view` starts the native loopback graph viewer. No model or OmniLAB is
needed to browse it. Version 0.7.2 uses CDN assets; use the local-assets
`Knowledge.ps1` library for the fallback ordinary search/view. Native MCP
search/read is a separate model-free retrieval path.

Codex-hosted generation uses the already authorized session: begin, plan, one page
at a time, submit claims, finish. Standalone CLI generation also exists upstream,
but requires its own provider/model configuration and inference authorization.
Starting a viewer does not grant that authorization. No automatic paid generation
is launched by the file watcher.

## New project checklist

Verify the exact personal Git root; back up existing instructions and wiki; review
ignore rules; install the project-scoped integration; write its manual wiki brief;
then initialize through the official lifecycle. Register only approved Markdown in
the local library. For Q&A, assign a new dedicated private Open WebUI KB and verify
completed indexing. A non-Git folder can use the Markdown library, but is not
silently converted into a native repository wiki.

Use update for subsequent changes. Initialization can replace generated content.
To remove the integration, use the owned uninstall operation and keep the Markdown
and backups. See [recovery](recovery.md).

## Scheduling and cross-project use

The generated cloud workflow is intentionally inert. The installer preserves an
existing workflow, or creates a manual-only disabled placeholder before native
initialization. No watcher starts paid regeneration. `link-wikis.mjs` calls the
pinned native workspace manager for only approved, completed Git wikis; it backs
up the prior workspace state. The fallback library also includes reviewed
non-Git Markdown, without silently initializing repositories.

The native viewer renders diagrams but its tested canonical-doc link returned
404; use the local library for ordinary text search and maintained-doc links.
Fresh-cache internet-disabled browser testing remains separate from local asset
bundling. Follow [OpenWiki setup](../../docs/OPENWIKI-SETUP.md) for installation,
standalone operation, a new project, and removal, and
[Open WebUI setup](../../docs/OPENWEBUI-KNOWLEDGE.md) for derived KBs and memory.

## Repository notes and explained reviews

Use [repository notes](../../REPO-NOTES.md) to find maintained authorities and
[the review contract](../../REVIEW.md) for correctness/security evidence,
plain-language before/after explanations, draft fix tasks and human integration
review. These instructions do not enable inference or expand runtime permissions.
Queued reviews remain blocked while the local reviewer is unqualified.

[Project workspace operations](../../docs/PROJECT-WORKSPACES.md) covers installation,
standalone start/stop, interface adapters, permissions, recovery and known gaps.
