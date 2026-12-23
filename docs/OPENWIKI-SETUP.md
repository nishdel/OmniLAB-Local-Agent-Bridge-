# OpenWiki installation and standalone use

OpenWiki is LangChain's repository documentation tool. This project uses version
**0.7.2** in a separate local Node environment. Codex researches the source and
writes each page; OpenWiki records claims, source versions, the work queue and
completion. Maintained `docs/` records remain authoritative. No new model account,
API credential, automatic paid session or local inference is needed for the
Codex-hosted generation path.

## Install the pinned tools

Use an existing supported Node runtime (OpenWiki requires at least 22.22.0).
Keep dependencies, caches and private state on the data drive. From the checkout:

```powershell
Set-Location knowledge-system/tools/openwiki
npm ci --ignore-scripts --no-audit --no-fund
Set-Location ../..
node install-openwiki.mjs install ..
node install-openwiki.mjs status ..
```

The checked-in package lock pins transitive packages. Do not use a global upgrade
or `--legacy-peer-deps` to fix a conflict. The separate OpenWiki environment avoids
its optional Mermaid peer conflict with the fallback viewer's pinned assets.
Some platforms require the locked better-sqlite3 prebuilt binary for retrieval;
inspect that package's install script and install only its matching official
prebuilt binary. A source compiler/toolchain install is a separate decision.

The public OpenWiki CLI's `integrations install codex --project PATH` is the
supported integration. Its default configuration assumes `openwiki` is on PATH.
Our small version-checked adapter calls the same installed transactional installer
with an explicit local Node command. It keeps the installer's ownership receipt,
backup/conflict detection and uninstall behavior. This internal override is
pinned and tested against 0.7.2; review it before upgrading.

The resulting files are project-scoped `.agents/skills/openwiki` and
`.codex/config.toml`. Existing manual rules are preserved. Restart Codex to discover
the new native MCP configuration. An already-running authorized session may use
the same official MCP server directly; it must still follow the page lifecycle.

The `openwiki-host.mjs` launcher sets `OPENWIKI_CONFIG_DIR` to the private
`knowledge-system/.local/openwiki-state` directory and disables optional telemetry
and LangSmith/LangChain tracing before importing OpenWiki. It exposes only the
official MCP lifecycle/retrieval server and never starts a model/provider agent.
Private state and dependencies are ignored by Git and excluded from public exports.

OpenWiki init can also create a scheduled GitHub Actions template with provider
credentials and tracing. The reviewed installer pre-creates an inert, read-only,
manually dispatched workflow whose only job is disabled; 0.7.2 preserves existing
workflow files. The pilot's newly generated template was backed up and replaced
with that inert policy before publication. Nothing was pushed or run remotely.
For an existing project, inspect its workflow separately: this installer never
overwrites an existing workflow. The upstream managed AGENTS snippet refers to
a schedule generically; this installation deliberately has no active schedule.

## Generate or update documentation

First review `.openwikiignore` and create a manually authored
`openwiki/INSTRUCTIONS.md` describing scope, authoritative docs and sensitive-path
exclusions. Back up an existing wiki before any initialization. Ask Codex:

> Initialize this repository's OpenWiki from the current source and tests. Keep
> maintained docs authoritative, preserve manual instructions, and distinguish
> implemented, tested, blocked and proposed claims.

The required order is begin → submit plan → next page → author assigned page →
submit its source-grounded claims, repeated sequentially → finish. A successful
finish is required before calling generation complete. Claims use `repo://`
references, ideally bounded line spans. Never edit generated claim sidecars,
indexes, provenance or the managed AGENTS block by hand.

For later changes, ask Codex to **update** the existing wiki. Do not reinitialize:
init can replace generated pages. Interrupted runs retain a durable queue and
resume through begin. Do not change implementation source midway through a run;
source drift can invalidate the plan. A newly scanned page does not mean its
historical tests ran again. The file watcher only stages files and reports drift;
it cannot launch Codex or model-driven regeneration.

## Browse independently

```powershell
.\knowledge-system\OpenWiki.ps1 view
```

The native graph viewer binds loopback, normally port 4321. Stop its owning
terminal with Ctrl+C. It needs no running language model or OmniLAB. The native
0.7.2 viewer uses CDN assets, so that viewer is not a native offline guarantee.
The separate `Knowledge.ps1 start` library uses local diagram/rendering assets and
ordinary text search over the same approved Markdown. Its default loopback port
is 4371. Native MCP search/read is also deterministic and model-free; it is tested
separately from browser navigation/search.

The tested 0.7.2 native UI renders the pilot diagrams but does not expose the
ordinary full-text search provided by the fallback library. A source link from
the wiki to `docs/ARCHITECTURE.md` returned HTTP 404 in that native viewer. Use the
loopback library for cross-links between wiki and maintained docs. No upstream
frontend fork was introduced. Fresh-cache, internet-disconnected browser testing
is a separate acceptance case; local bundled assets alone do not prove it ran.

Standalone OpenWiki CLI generation is another supported upstream mode, but it
requires a configured model/provider and can make inference calls. It is not the
default here and is not authorized by starting a viewer. OpenWiki personal-brain
connectors and scheduled model regeneration are not configured in this setup.

## Add a new personal project

1. Verify its exact Git root and owner-approved scope. Do not register an employer
   repository or a folder containing unrelated personal data.
2. Back up existing AGENTS, wiki/instructions and project MCP configuration.
   Install with `node knowledge-system/install-openwiki.mjs install PROJECT_PATH`
   from this tools checkout. This points that project's MCP configuration at this
   pinned tools installation; moving the tools requires a reviewed reinstall.
3. Review ignore rules and the manual wiki brief, then initialize through the
   Codex lifecycle. A non-Git project can use the Markdown fallback, but the native
   repository lifecycle requires Git; do not silently initialize Git to claim support.
4. Add one exact root, a nonempty sentinel and reviewed Markdown filenames to the
   private knowledge registry. Include generated wiki pages deliberately. Explicit
   files are safest; directory scopes admit newly added Markdown automatically.
5. Run `Knowledge.ps1 scan`, check successful source staging, open the pages and
   search. A failed/unmounted source must not authorize mirror deletions.
6. When the Open WebUI sync adapter is configured, assign a **new dedicated private
   KB** for this source and verify completed indexing. Never point oikb cleanup at
   unrelated pre-existing KB contents. Q&A needs its own retrieval/citation tests.

Cross-project native workspace linking is available through `openwiki link` for
existing generated wikis. Restrict its discovery path to approved roots. It is
optional; the local library's explicit registry already provides project navigation.

This deployment uses `node knowledge-system/link-wikis.mjs` to save an **Approved
local documentation** workspace containing only registered, completed Git wikis.
The small version-checked adapter calls 0.7.2's native workspace persistence API;
it avoids broad folder discovery and backs up the prior workspace registry. It
does not generate pages or invoke a model. After registering another completed
wiki, rerun it, then verify `openwiki_search` and `openwiki_read` for that member.

## Recover and remove

Use `OpenWiki.ps1 status` to inspect integration ownership. Use
`OpenWiki.ps1 uninstall` to remove only the installer's exact managed skill/config;
it refuses unmanaged drift. Keep the Markdown and backups. Restore a prior
reviewed dependency lock in a separate tool environment if an upgrade fails.
No Docker volume, chat database, model or OmniLAB job data needs relocation or
deletion to uninstall documentation tooling.

See [knowledge system](KNOWLEDGE-SYSTEM.md) for current integration coverage and
the private evidence ledger for actual acceptance results.

## Repository notes and review setup

For a new enrolled project, add a short maintained `REPO-NOTES.md` linking its
real architecture, decisions, tests and known boundaries. Add a reviewed
`REVIEW.md` contract for correctness/security evidence and human integration.
Preserve existing AGENTS.md content and append only the relevant checkpoint.
Reference these records in manual `openwiki/INSTRUCTIONS.md`, then update the
wiki through its supported lifecycle. Add the new documents explicitly to the
private sync allowlist; do not broaden it to secrets or raw conversations.

Shared skills come from the reviewed, versioned registry. Activate only supported
runtime copies, verify hashes and retain previous versions. See
[project workspace setup](PROJECT-WORKSPACES.md) for the separate loopback service,
Codex/OpenHands MCP adapters and Open WebUI project controls. OpenWiki itself
remains a documentation/index/viewer tool; repository writes are enforced by the
scoped adapter and the selected execution runtime.
