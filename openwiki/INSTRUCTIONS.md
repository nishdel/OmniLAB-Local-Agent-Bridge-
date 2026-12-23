# Maintainer brief

Maintain a plain-language repository wiki in English. Existing docs/ARCHITECTURE.md,
docs/DECISIONS.md, docs/WORKFLOW.md and dated qualification records are authoritative.
Explain current working-tree behavior separately from releases and historical tests.
Document the documentation installation itself, standalone use and adding projects.
Preserve three lanes: Codex direct; read-only Ollama advice without OpenHands;
bounded implementation through OpenHands. Providers and roles are separate.
Keep paused pilots, G1/G2, resource admission and existing runtime limits unchanged.
Strata stays experimental/standalone and stopped. Exclude Janas from new system
architecture diagrams and capability registration. Never access private state,
chat transcripts, credentials or screenshots. Obey .openwikiignore.
No automatic agent generation, model downloads or hidden cloud fallback. Never
claim Q&A, memory persistence or live inference merely from file/API fixture tests.
Use source links, small diagrams, a glossary, operational/recovery instructions,
and explicit implemented/tested/blocked/proposed labels. Keep this manual brief.

Repository guidance: use REPO-NOTES.md as an authority map and REVIEW.md for the
review contract. Explain their boundaries without duplicating the canonical
architecture. Do not describe queued or blocked reviews as successful inference.
