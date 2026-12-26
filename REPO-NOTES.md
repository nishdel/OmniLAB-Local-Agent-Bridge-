# Repository notes

This is a routing note for humans and agents, maintained by the supervisor.
It does not replace the architecture or authorize tools. Read only the links
needed for the current task.

- Start: [README](README.md), [plain-language guide](docs/USER-GUIDE.md), [documentation index](docs/index.md).
- Authority: [architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md), source and tests.
- Agent boundaries: [AGENTS.md](AGENTS.md), [review contract](REVIEW.md).
- Documentation installation, standalone use and another project: [OpenWiki setup](docs/OPENWIKI-SETUP.md).
- Conversation history and memory: [Open WebUI operations](docs/OPENWEBUI-KNOWLEDGE.md).
- Scoped checkout and review workflow: [project workspaces](docs/PROJECT-WORKSPACES.md).

Record facts, proposals and dated evidence separately. A generated page is a
derived explanation, not a new implementation or a rerun of a historical test.
Use the existing documentation checker, pytest, Ruff and public-source audit as
required by AGENTS.md; choose focused checks for the actual change. Native
Windows full-suite runs also require usable Tcl/Tk. Never report unavailable
hardware or live inference checks as passed.

Local deployment details, account identifiers, credentials, personal memory,
screenshots and raw task conversations remain outside portable documentation.
