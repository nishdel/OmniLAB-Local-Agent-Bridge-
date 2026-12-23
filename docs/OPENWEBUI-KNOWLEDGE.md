# Open WebUI knowledge, history and memory operations

This working-tree integration targets the **installed Open WebUI 0.12.3** and
**oikb 0.5.0**. It reuses the existing account, Docker volume, native Knowledge
Bases, chat database, memory table and skill workspace. It adds no vector service,
chatbot inside OpenWiki, host-shell agent, paid API or model download. Deployment
details, account identifiers and backups belong in the ignored private directory.

## Daily use

Open the existing Open WebUI site and select **Knowledge & Memory Controls**.
This deterministic native pipe does not call a language model. Type `/help`.
If the native chat sends its Memory option as off, the privacy filter treats that
as an opt-out. Enable Memory before starting a new Controls chat when recall is
wanted. An excluded conversation remains excluded; enabling a toggle later does
not silently reimport it. Native UI toggle/default behavior still needs the
separate real-account acceptance test.

| Input | Result |
|---|---|
| `/docs your question` | Up to three native retrieval excerpts from fresh, completed project indexes |
| `/recall distinctive words` | Up to four relevant native memories or historical utterances from other saved chats |
| `/memories` | Native memories with source metadata |
| `/remember explicit statement` | Save an explicitly reviewed statement; can deliberately restore a forgotten key |
| `/pending` | Up to ten original user statements awaiting review |
| `/accept CHAT_ID MESSAGE_ID` / `/reject CHAT_ID MESSAGE_ID` | Resolve a pending statement explicitly |
| `/correct MEMORY_ID replacement text` | Correct the native memory and invalidate its old vector entry |
| `/forget MEMORY_ID` | Delete the managed native memory and suppress reimport of its source/key |
| `/status` | Separate source-scan, indexing and memory-processing states |

Native **Settings → Personalization → Memory** remains available for ordinary
review, editing and deletion. The adapter observes native edits/deletions; it does
not overwrite them from an independently writable copy. Ambiguous pronouns such
as “correct that” require selecting a record; no guessed mutation is performed.

The separate **Local Project Assistant (inference approval pending)** profile
is configured but inactive. Its selected existing base model, finite output and
context limits are deployment settings; the original default and voice/search
profile are preserved. Natural-language model answers, paraphrase/follow-up
quality and live citations remain **BLOCKED** until separate inference approval
and real validation. Deterministic excerpts are not proof of those capabilities.

## Start, stop and recover synchronization

From the tools checkout, with existing Docker access:

```powershell
.\knowledge-system\Knowledge.ps1 sync-start
.\knowledge-system\Knowledge.ps1 sync-status
.\knowledge-system\Knowledge.ps1 sync-stop
# One bounded catch-up cycle, useful for diagnosis:
.\knowledge-system\Knowledge.ps1 sync-once
```

The hidden worker runs a cycle, then waits 30 seconds. It does not start Docker,
Open WebUI, OmniLAB, OpenHands or Ollama. The documentation viewer has its own
`start`/`stop` controls and remains usable while synchronization is stopped.
No Windows startup task is installed. Start the worker after reboot when wanted.

Every cycle scans the explicit Markdown registry and publishes immutable hashes.
Only a successful complete nonempty source scan can authorize oikb cleanup in
that source's dedicated private KB. Missing roots, sentinels, required directories,
unreadable files and failed scans retain the prior index and disable stale lookup.
Renames are add/delete pairs. Unchanged hashes skip upload. Per-source SQLite
locks and atomic checkpoints permit catch-up after a stopped process.

A source gets at most three automatic failed indexing attempts per generation,
with a 60/120/240-second backoff. The failure budget survives worker restart.
After inspecting the error, stop the worker and use `sync-once` for an explicit
retry budget reset; normal resource admission still applies. A new document
generation or successful sync clears its prior failure budget.

Indexing is deferred with less than **8 GiB available host RAM**, while any
Ollama model is loaded, or when admission cannot be checked. Admission is checked
again before each source. One upload is processed at a time. This is a conservative
additional documentation gate, not a relaxation of any existing inference gate.
The already configured small native embedding model is used; the installed large
embedding model is not selected. A loaded model is never forcibly unloaded.

The worker uses the official oikb manifest/diff/cleanup/upload implementation,
then checks every file's native processing state and expected file count. An
upload receipt alone is not called indexed. The Controls pipe checks a source
lease no older than 120 seconds and requires its generation to match the completed
index. It uses the native query API directly, without a model-generated search
query, reranker or autonomous tool loop. If the worker is stopped, restart it to
answer from current docs; stale data is not silently substituted.
Wiki excerpts are also withheld when native generation is incomplete or recorded
claim evidence has changed. Current canonical documents can still be retrieved;
their citation reports the separate wiki state.

## Persistence and memory boundaries

Open WebUI's saved chats/messages remain the original record, with native IDs,
roles, timestamps and branch/edit structure. The adapter does not copy a live
database or retain a second transcript archive. It reads through the installed
native models and processes changed visible message hashes. It scans the ID set
to detect withdrawals only after a successful complete scan. Original questions
remain independent of extraction success. Native failure, cancellation and restart
behavior require their own acceptance evidence; source inspection is not a live
test of those paths.

The metadata SQLite file stores source IDs, hashes, queue status, native-memory
bindings and suppression records. Native `memory` rows hold the actual memory
content and provenance: source chat/message/hash, local-only scope, confirmation
status, correction time and superseded hash. Capture has no generative dependency.
Only narrowly recognized, explicit low-risk color and answer-length preferences
auto-save. Other supported direct preference/goal/remember statements enter review.
This conservative rule extractor is not general natural-language understanding.
Questions are history, not facts; assistant answers never become user memories.

Recall reads native rows and relevant visible utterances, with at most four
700-character excerpts. It labels assistant/user utterances as historical, not
verified facts. Old recognized preference statements are suppressed after a
correction/deletion. Native memory vectors touched by this adapter are invalidated;
its bounded memory lookup reads authoritative rows instead of maintaining another
semantic index. Broad semantic paraphrase recall is not claimed.

Temporary/local/channel IDs, explicit private/no-memory metadata, a disabled
memory feature recorded by the filter, and an explicit “no-memory” statement are
excluded. An opt-out applies to the whole saved conversation. Native temporary
chat retention is controlled by Open WebUI; this adapter promises exclusion from
derived recall, not browser or forensic erasure. Secret-pattern matches and hidden
reasoning/tool outputs are excluded. Detection is deliberately incomplete, so do
not treat it as a universal secret detector.

“Forget” removes the active derived memory and suppresses recreation. Original
chat records and consistent backups remain. Delete the original chat separately
when that is the desired scope. Existing open browser pages may retain displayed
text until reloaded. No forensic erasure or account-wide encryption change is
claimed. Keep private backups protected and out of repositories/cloud prompts.

## Privacy and permission enforcement

The native global privacy filter turns off automatic native memory injection and
memory-tool features before provider processing. Only the authenticated owner's
deterministic local Controls pipe reads personal records. It denies other accounts,
does not expose a personal-history endpoint to coding agents, and grants no host
shell tool. The inference profile stays inactive pending validation.
Controls chats are marked private before a reply is produced; switching one to a
model is blocked, preventing recalled personal text already in the conversation
from being forwarded through a later model switch. Start a separate model chat.
Native clones retain the restriction through their recorded model identities.
Controls assistant replies are derived displays and are excluded from further
history recall, so a forgotten fact is not revived through an earlier reply.
Manually copying private text into another client is a separate disclosure.
Existing account administrators and direct native APIs remain part of Open WebUI's trust
boundary; this adapter is not a replacement authentication system.

The dormant retrieval-first filter requires explicit deployment approval flags,
an exact approved local Ollama endpoint list and the expected provider/model
identity before it can supply bounded evidence to a model. Personal recall needs
its own flag. Those flags are unset; activating a profile alone does not bypass
the inference gate. Automatic relevant context in model conversations remains
unverified until that separately authorized test.

The privileged deployment command is an operator tool, never an agent skill.
Inside the container it uses the entry point's existing secret to make a five-minute
native owner token. The token stays in the process; it is not saved, printed or
returned to the host. API keys remain disabled. Do not expose this maintenance
script as an unrestricted callable tool. The host sync interface accepts only
approved source IDs and immutable snapshot hashes, and receives aggregate memory
counts/status rather than personal contents.

The existing Docker port/network configuration is preserved. Any pre-existing
LAN binding or permissive CORS setting is a documented deployment gap, not a new
security guarantee. New documentation listeners bind loopback. Filesystem ACLs
are not encryption; encryption coverage must be assessed separately.

## Installation and a new project

1. Inspect the installed version, source/schema, native embedding cache, account
   permissions and volume. Obtain a consistent SQLite backup using SQLite's
   backup API inside the container before native configuration changes.
2. Use an isolated data-drive environment for `oikb==0.5.0`. The Windows dependency
   lock records hashes from the approved install. The container reuses its installed
   compatible dependencies and a copied pure oikb package; no broad server upgrade.
3. Copy the reviewed `openwebui_admin.py`, `knowledge_memory.py`, native filter and
   Controls pipe into the existing data volume's `local-knowledge` directory. Keep
   its config private and directory access restricted to the existing operator.
4. Configure one approved owner, inactive profile ID, installed base model and
   exact source IDs. Run the scoped admin `setup`, `install-controls` and
   `install-skills` actions. Installation uses native versioned APIs and private
   access grants. Do not reuse an unrelated existing KB or function ID.
5. Register reviewed Markdown in the private host registry, add the corresponding
   source to the private deployment config, and run `setup` to create its private
   KB. Preserve previously assigned IDs. Start sync; inspect completed indexing,
   citations and exclusions before declaring that project covered.
6. Generate the project's wiki with the procedure in [OpenWiki setup](OPENWIKI-SETUP.md).
   Generation is an explicit authorized Codex task; synchronization never starts it.

Native Open WebUI skills are imported from the reviewed hashed registry. Updates
refuse unmanaged drift and use native version history; only instruction bundles
are shared. Select relevant skills on demand. Exporting/importing skills does not
grant execution rights or prove a successful OpenHands coding run.

## Rollback

Stop the sync worker first. Disable the newly managed filter/pipe and inactive
profile through native controls before removing their supporting files. Remove
only the dedicated KBs and managed skill IDs listed in the private receipt, if
desired. Keep unrelated native records, profiles and Docker volumes intact.
Restore an individual managed function/skill version through native history where
possible. A whole-database restore needs an outage and loses subsequent changes;
take a new consistent backup first, then use the documented private restore plan.
Never use a Docker volume-reset command. Test restoration into an isolated path
before considering replacement of the live database.

After restoring a database, rebuild the derived metadata/index checkpoints from
the restored authorities. Retain the suppression ledger if deletion choices made
after the backup must remain in effect; do not resurrect forgotten memories by
restoring an old snapshot without an explicit deletion-scope decision.

## Repeatable isolated native storage test

`verify_native_memory.py` runs inside the installed container with a **new** path
under its dedicated `local-knowledge/fixtures` directory. `create --fixture PATH`
uses the installed schema and native storage methods; `restart --fixture PATH`
must run in a separate process. It refuses the live data directory, isolates
SQLite, static assets and vector data, and denies socket connections. The test
covers saved/edited synthetic messages, a synthetic failed-response record,
correction and deletion suppression. It does not call the completion endpoint,
restart the application container, or prove the browser saved a canceled turn.
Its two phases passed on 18 October 2026; failed preliminary fixture setup
attempts are retained in the private ledger.

## Exact identifiers and missing evidence

The Controls documentation route uses native semantic retrieval for natural
language. For code/file identifiers it first scans only current, hash-verified
approved Markdown snapshots and returns at most three short cited excerpts.
This fixes observed identifier ranking gaps without another index or model.
A missing identifier returns an explicit no-occurrence response. The scan is
bounded to 3,000 files, 32 MiB and 512 KiB per file; stale/unavailable sources
cannot satisfy it. General semantic similarity can still return unrelated
passages for a question with no answer. Controls labels them as excerpts, not
an answer; generated-answer rejection and follow-up quality remain unaccepted
until live model qualification.
