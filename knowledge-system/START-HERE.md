# Your local project library

This library brings selected project documentation into one browser. Use the
search box for a phrase or exact identifier, or choose a project. Browsing and
diagrams do not need a running language model.

## Start with a question

| You want to understand… | Start here |
|---|---|
| What the local agents do | [OmniLAB documentation](../docs/index.md) |
| How Codex, local advice and coding differ | [The three lanes and their evidence](../docs/WORKFLOW.md) |
| Which component stores or controls what | [Architecture](../docs/ARCHITECTURE.md) |
| How to run an application by itself | [Standalone operations](../docs/OPERATIONS.md) |
| Why a design choice was made | [Decision records](../docs/DECISIONS.md) |
| How to recover after a failed task | [Recovery](../docs/RECOVERY.md) |
| What was actually verified | [Release gates](../docs/RELEASE-READINESS.md) |
| How this documentation and memory work is progressing | [Knowledge system](../docs/KNOWLEDGE-SYSTEM.md) |

Choose another project in the left-hand list to read its own introduction,
architecture and testing guides. Each project remains independent. Documents
describe their source checkout, which can differ from an installed release.

## How to read status claims

**Implemented** describes code or configuration that exists. **Tested** requires
a recorded execution and date. **Blocked** identifies a condition that prevents
the test or operation. **Proposed** is a suggestion, not current behavior.
A newly scanned page can contain an older test report; check the test's date.

The local library and file watcher work now. The official OpenWiki pilot has
completed. Open WebUI's private KBs, native skills and local memory Controls are
configured; indexing, live answers and native conversation acceptance have their
own reported gates. Existing voice and web-search settings are preserved.

## Small glossary

- **Codex** reviews and maintains the approved project records.
- **OpenWiki** generates source-grounded linked project wikis; the installed
  Codex pilot completed its native lifecycle. [Installation and new projects](../docs/OPENWIKI-SETUP.md).
- **Open WebUI** is the conversational interface and owner of chats and memories.
- **Ollama** serves the already-installed local models.
- **OpenHands** performs only authorized, bounded coding and tests.
- **OmniLAB** optionally coordinates jobs and governance; this library does not
  require it to be running.
- **Retrieval** means selecting relevant passages before answering a question.
- **Synchronization** copies changes into a derived collection; it does not make
  that collection the original source.

Private chat history, memories, credentials and screenshots are not in this
library. Correct project facts in the maintained Markdown; then the watcher can
refresh their derived view. See **Sync status** for the last successful source scan
and the separate pending wiki/indexing states.
