# Local documentation and shared knowledge

**Working-tree implementation, 18 October 2026. The complete knowledge system is
not yet fully accepted.** The official OpenWiki 0.7.2 Codex pilot completed its
native lifecycle and expanded to four further Git projects. Approved Markdown
browsing/search, source snapshots, six native
Open WebUI KBs, deterministic memory Controls, a metadata catch-up adapter, native
skill imports and project handoffs are implemented. Indexing is resource-gated;
live sourced answers and OpenHands inference remain blocked. Conversation/memory
fixtures pass offline tests; production native acceptance is reported separately.
Installation and standalone/new-project procedures are in
[OpenWiki setup](OPENWIKI-SETUP.md) and [Open WebUI operations](OPENWEBUI-KNOWLEDGE.md).

## Start here

The project library is a readable copy of selected maintained documentation.
The original Markdown remains authoritative. A search finds words in those
documents without a language model. Diagrams render from a local Mermaid asset.
It serves only on the Windows loopback interface; it is independent of OmniLAB.

After a private runtime configuration is prepared, use:

```powershell
.\knowledge-system\Knowledge.ps1 start
.\knowledge-system\Knowledge.ps1 status
.\knowledge-system\Knowledge.ps1 scan
.\knowledge-system\Knowledge.ps1 stop
```

Open the loopback URL printed by `start` (this installation uses port 4371).
The search field searches document bodies and exact identifiers; select a
project to narrow it. Links inside the approved collection open locally.
References outside that collection are labelled rather than silently importing
more files. Public HTTPS source links open only when clicked. Images are
excluded, including historical screenshots. **Sync status** distinguishes source
staging, wiki regeneration and Open WebUI indexing.

The existing Open WebUI account is the place to review native memories in
**Settings → Personalization → Memory**. **Knowledge & Memory Controls** adds
deterministic scoped lookup and review. The separate Local Project Assistant
profile is configured but inactive pending live inference approval and validation.
The existing voice/web-search profile is preserved. No model has been downloaded,
loaded, replaced or silently substituted by the documentation watcher.

## Words used here

| Term | Meaning |
|---|---|
| Canonical | The original maintained source, where corrections are made |
| Wiki | Linked explanations whose claims refer back to project evidence |
| Knowledge Base | Open WebUI's derived retrieval collection, not a second architecture editor |
| History | Original questions and visible responses, including failed attempts |
| Memory | A selected durable user statement or context record with provenance |
| Skill | Reusable instructions; it does not grant a tool or shell permission |
| Index | Rebuildable lookup data derived from an authoritative source |
| Stale | Source changed or synchronization cannot establish freshness |

## Authority and boundaries

The [implementation plan](../knowledge-system/PLAN.md) owns the collection/access
matrix and intended data flow. It does not supersede [architecture](ARCHITECTURE.md),
[decisions](DECISIONS.md), the [three execution lanes](WORKFLOW.md), or existing
inference admission. Strata remains standalone/experimental and stopped. No
pilot, G1/G2 approval, resource threshold or runtime profile is changed.

Project documents may be shared with the approved project clients. Original
conversations and personal memories stay in the Open WebUI account and are denied
to cloud clients by default. There is no transcript importer, ChatGPT export
import, hidden-memory access, browser credential extraction or cloud fallback.

The registry is an exact list of approved roots and documents; additional
projects are denied until registered deliberately. It excludes unregistered
private/employer locations, credentials, `.env`, sessions, hidden configuration
and screenshots. The content scanner quarantines recognized secret patterns;
this is not a universal secret detector. Path confinement, source selection and
review remain necessary. The local viewer is for project documents only; it is
not an authenticated personal-memory server. Local filesystem permissions are
not encryption.

## What runs automatically

The viewer worker checks approved sources every **30 seconds** while running.
It hashes files, preserves immutable complete snapshots and rebuilds the viewer
only when document hashes, source status or source revision change. New files
are included only within explicitly approved document directories. Exact-file
allowlists need an explicit registry edit to expand. Renames are add/delete pairs.

Native OpenWiki claim receipts are checked against their cited repository-file
hashes. Changed evidence produces a visible **STALE — explicit update queued**
state; it never starts generation. This covers recorded file evidence, not every
possible uncited architectural change. Unsupported evidence versions are counted
as unchecked. Preserve this coverage limitation when reading a complete status.

Each source has a SQLite process lock. Crash releases the lock; a new scan can
catch up. A missing root/sentinel/directory, unreadable file, concurrent source
change or scan failure records **unavailable** and retains the last complete
checkpoint. The viewer removes unavailable collections from active lookup.
An empty scan never means "delete everything." Snapshots are hash-checked and
capped at **256 MiB**; reaching capacity is an error requiring cache review,
not silent data loss. Status is overwritten atomically instead of an unbounded
log. No original chat database is copied or modified by this worker.

The viewer worker does **not** start downstream processing. The separately
controlled `sync-start` worker runs oikb after admission and inexpensive metadata
catch-up independently of indexing. It never starts OpenWiki generation, Codex
sessions or inference. See [Open WebUI operations](OPENWEBUI-KNOWLEDGE.md) for its
cadence, limits and failure behavior. No operating-system scheduled task was installed.

## Selected upstream path and remaining integration

- [LangChain OpenWiki](https://github.com/langchain-ai/openwiki) **0.7.2** is the
  installed version, with its project-scoped Codex integration and successfully
  completed seven-page/14-claim pilot lifecycle on 18 October 2026. Its current native
  viewer depends on CDN assets; the fallback uses the same approved Markdown
  with existing **marked 17.0.5** and **Mermaid 11.12.2** assets.
- [oikb](https://docs.openwebui.com/ecosystem/knowledge-base-sync/) **0.5.0** is the
  installed synchronization companion. Its documented server floor is 0.9.6; the
  inspected installed Open WebUI source and runtime report **0.12.3**. Use a new dedicated
  private KB for each source, because sync cleanup reconciles the KB's contents.
  Do not aim it at an unrelated existing collection. Confirm the installed
  endpoint schemas, completed file processing and actual retrieved passages.
- [Open WebUI memory](https://docs.openwebui.com/features/chat-conversations/memory/)
  remains the memory authority. Version 0.12.3's installed source includes native
  metadata and bounded injection, but background review is an in-memory task
  scheduled after a successful answer. That alone does not provide the required
  durable extraction queue, failed-turn processing or deletion suppression.
  The small metadata adapter addresses those gaps with IDs, hashes, queue states
  and tombstones. Facts remain native memory rows; no second writable memory store
  or copied transcript archive has been created. General semantic extraction is not claimed.
- The exact installed language-model inventory includes `qwen3.8:27b`; the
  existing default is preserved. A separate local conversational profile must
  bind an inspected approved endpoint, finite output/time limits, bounded
  retrieval and no arbitrary host tools. Do not auto-load the installed large
  embedding model or enable automatic cloud fallback.

Authenticated configuration and an initial count-only memory catch-up succeeded.
Indexing and user-facing native acceptance retain separate results. Dependencies
are isolated on the data drive; OpenWiki has a transitive npm lock, and the oikb
Windows lock records resolved wheel hashes. No broad existing-runtime upgrade occurred.

## Shared skills and task outcomes

The [registry](../knowledge-system/skills/registry.json) holds six reviewed
instruction-only bundles: documentation evidence, documentation maintenance,
planning/handoffs, diff review, bounded debugging and memory correction. The
memory-correction bundle is restricted to Open WebUI. Existing OmniLAB TOML
skills remain authoritative for its configured workflows and are not replaced.

```powershell
python knowledge-system/skill_registry.py list --runtime codex
python knowledge-system/skill_registry.py verify --runtime openhands
```

Export one compatible version on demand with `export --skill ID --runtime NAME
--destination DIR`. Export does not activate it. `activate-codex` installs a
hash-verified native `.agents/skills` copy and archives its version; it refuses
unmanaged changes. `rollback-codex` restores a verified prior managed version.
Both require `--skill`, `--destination` and `--archive`. This installation has
five Codex copies installed; a subsequent Codex session must verify native
discovery. Six compatible bundles are imported through Open WebUI's native skills
API. The installed standalone SDK 1.54.0 parsed one exported documentation skill
as an on-demand AgentSkills bundle with no tools/resources. The registry owns
version 0.1.0; that SDK defaults an absent YAML version to 1.0.0. Preserve the
registry receipt when loading/exporting it. This parser check did not activate a
profile, widen execution rights or run a coding agent.
Loading instructions grants no execution rights.

`AGENTS.md` now requires a documentation-impact check and structured outcome.
`record_outcome.py` accepts only project-scoped outcomes with explicit independent
review, source revision, evidence, changes, decisions, tests and blockers.
Claims distinguish proposals, facts, decisions and observed tests. Local-agent
output requires independent review. The CLI validates the supplied review record;
it does not authenticate the reviewer. A runtime must enforce who may publish.
This is a **workflow checkpoint**, not
an automatic lifecycle hook or a transcript scraper. It cannot prove every
future task followed the instructions.

## Verification and recovery

Run the standalone checks without inference:

```powershell
python -m pytest knowledge-system -q -p no:cacheprovider
python -m ruff check knowledge-system
python scripts/check_docs.py
python scripts/prepare_release.py --help
```

Tests use disposable fixtures and real worker processes. They cover incremental
scan, rename/delete, source-unavailable catch-up, killed-process lock recovery,
tampering, secret-pattern quarantine, client-scope denial, HTTP host rejection,
watcher restart, approved skill versions/rollback and handoff review/type gates.
Memory fixtures also exercise correction, deletion suppression, private-chat
model-switch restrictions and exclusion of recalled assistant text. Fixture
checks do not prove browser/completion persistence, live model answers or
OpenHands execution. Native OpenWiki lifecycle/search/read and the separately
recorded native API checks have their own dated deployment evidence.

Private deployment paths, backup hashes, timestamps, evidence and the A–L
acceptance ledger are in `knowledge-system/.local/HANDOFF.md`. That directory is
ignored and must never be added to a public export. Eight baseline source files
were backed up and hash-checked before edits. Stop the documentation worker
before restoring its backed-up files. Rebuild derived snapshots from their
approved originals; do not reset Docker volumes. Runtime data and original chats
have not been migrated. No forensic-erasure claim is made for retained backups.
An already open browser tab holds its loaded snapshot until reloaded; refresh it
after a source correction or deletion. Persistent browser caching is disabled.

### Dated implementation checks, 18 October 2026

Sixteen focused knowledge checks passed in 27.00 seconds, including real owned
viewer processes and repeated UTF-8 checkpoint reads on Windows. A default-encoding
failure found during real source scans was repaired and covered by that regression.
After a nullable-feature handling fix, all six memory checks also passed in
1.00 second using a data-drive fixture directory. A preliminary
rerun failed at fixture setup because the default Windows temporary directory
was inaccessible; that result is retained, not presented as a code pass.

The installed Open WebUI native models passed an isolated database test and a
separate-process restart check: original question and failed-response record,
message edit, bounded new-context recall, correction, deletion and suppression.
No completion API or production synthetic conversation was used. A consistent
backup was restored into a separate database and all 48 tables matched. Native
skill create/update/rollback/delete checks passed; a later broad baseline assertion
failed because another task had changed the existing voice profile. This task
did not change or revert that profile.

Five official wiki lifecycle completions and cross-workspace MCP search/read
passed. Ordinary browser search and diagrams were checked separately. The native
viewer's canonical-doc link returned 404; the local library handles those links.
Fresh-cache internet-disabled browser testing, production canceled-turn capture,
real sourced model answers and bounded OpenHands execution remain unverified or
blocked. At the recorded checkpoint, 32 earlier pilot documents reported native
processing complete; later source versions and other KBs were deferred below the
8 GiB RAM gate. This is not full synchronization acceptance.

### Review extension, 19 October 2026

[Project workspaces](PROJECT-WORKSPACES.md) documents the installed scoped service,
owner-only Open WebUI controls, native MCP adapters, exact candidate explanations,
durable correctness/security queues and permission boundaries. Repository notes
and REVIEW.md now route the six enrolled projects to maintained authorities.
Ten reviewed instruction-only skills are registered; nine are Codex-compatible.
The two updated skills retain their previous versions for rollback.

The live status on 19 October reports all six dedicated KBs indexed. This
supersedes the earlier resource-deferred snapshot only for completed indexing;
it does not establish generated sourced Q&A or the production chat tests.
Local review qualification, real OpenHands model execution and native in-chat
integration approval remain blocked or not connected as stated in the new guide.
