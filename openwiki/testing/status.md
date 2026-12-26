---
type: testing
title: "Test evidence and what it does not prove"
description: "Test evidence and what it does not prove with maintained source references and explicit operational boundaries."
tags: [local, documentation]
sources:
  - id: openwiki-source-4c4c742986882d16adf63ea7
    resource: repo://knowledge-system/test_outcomes.py
  - id: openwiki-source-1b4e5b14f9e3b4668ddd9f2c
    resource: repo://knowledge-system/test_service.py
generated: { by: "codex", at: "2026-10-18T12:46:23.776Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-10-19T15:53:52.520Z
---

# Test evidence and what it does not prove

This wiki describes the current working tree, not a newly released application.
Execution receipts live in the dated private deployment report; historical release
records keep their original timestamps. A regenerated page does not rerun a test.

## Deterministic documentation checks

`test_catalog.py` exercises scoped incremental additions, changes, renames,
deletions, unavailable sources, secret quarantine, disclosure denial, locks,
process death and atomic snapshot failure. `test_service.py` starts a real
disposable worker and checks HTTP behavior, source changes, outages and restart.
`test_skills.py` checks compatible export, hash drift, version changes and rollback.
`test_outcomes.py` checks explicit review and proposal/fact/observation boundaries.

These tests use harmless fixtures. They do not prove model accuracy, successful
Open WebUI retrieval, private conversation retention or OpenHands live execution.
The repository rules also require pytest, Ruff, documentation/public-source audits
and package inspection. Native companion tests require a usable Tcl/Tk runtime.

## Separate acceptance surfaces

Verify native MCP search/read separately from browser navigation, exact text search
and diagrams. For a full offline claim use a fresh cache with internet unavailable.
For documentation Q&A inspect retrieved passages, source links, paraphrases and a
no-evidence answer in a genuinely new chat. Upload success is not indexing success.

For conversation/memory acceptance test failed/cancelled answers, edits, restart,
new-chat recall, correction, deletion suppression and temporary/no-memory exclusion.
A question must remain original history without becoming an asserted personal fact.
A proposed architecture change must not replace verified implementation status.

Blocked live inference retains its existing resource/approval gates. Synthetic
checks cannot satisfy those gates or certify experimental Strata integration.

See [historical release readiness](../../docs/RELEASE-READINESS.md),
[current knowledge coverage](../../docs/KNOWLEDGE-SYSTEM.md), and
[contribution workflow](../workflows/contributing.md).

## Dated knowledge implementation evidence

The maintained [verification record](../../docs/KNOWLEDGE-SYSTEM.md#dated-implementation-checks-18-october-2026)
records 16 focused checks, native isolated database/fresh-process storage tests,
consistent backup restoration and separate native wiki/skill checks. These are
working-tree observations on 18 October 2026. The native storage fixture denies
network connections and never calls a completion endpoint; it does not prove a
real browser saved a canceled turn. Early fixture and Windows encoding failures
are retained in the private ledger together with their repairs.

Live sourced model answers, full native synchronization mutation acceptance and
a bounded OpenHands coding run are not established by those results. Current
resource and approval blockers remain in force.
