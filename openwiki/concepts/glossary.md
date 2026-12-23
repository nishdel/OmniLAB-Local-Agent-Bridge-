---
type: concept
title: "Words used in this project"
description: "Words used in this project with maintained source references and explicit operational boundaries."
tags: [local, documentation]
sources:
  - id: openwiki-source-64f5d875d7a3eed600ddaddb
    resource: repo://docs/KNOWLEDGE-SYSTEM.md
  - id: openwiki-source-f16c08337d7f73609dd16d80
    resource: repo://knowledge-system/START-HERE.md
generated: { by: "codex", at: "2026-10-18T12:46:23.776Z" }
verified:
  - by: openwiki/0.7.2
    at: 2026-10-19T15:53:52.520Z
---

# Words used in this project

| Word | Meaning here |
|---|---|
| Canonical source | The maintained original; edit this to correct a project fact |
| Wiki page | A linked explanation supported by repository evidence |
| Claim | A falsifiable fact tied to versioned source evidence by OpenWiki |
| Knowledge Base | Open WebUI's derived retrieval collection |
| History | Original saved user questions and visible assistant responses |
| Memory | A selected durable user/context record with provenance |
| Skill | Reviewed reusable instructions, not execution permission |
| Provider | The model-serving endpoint, separate from an agent's role |
| Handoff | A structured record of changes, decisions, tests and unresolved work |
| Snapshot | An immutable complete copy of the approved document scope |
| Admission gate | A resource/permission check before a workload may run |
| Standalone | Usable without OmniLAB, subject to that application's own dependencies |

## Read status carefully

**Implemented** means code/configuration exists. **Tested** needs a real recorded
execution, time and scope. **Blocked** identifies what prevented verification.
**Proposed** describes future work. A synthetic provider or fixture can verify a
control path without proving real inference or model quality. A current scan of
an old test report does not re-date the test.

Original conversations belong to Open WebUI's account database. A question is not
a verified preference, and an assistant suggestion is not an observed fact.
Native memory and derived indexes must not become competing editable authorities.
See [knowledge system](../../docs/KNOWLEDGE-SYSTEM.md) and
[testing and limits](../testing/status.md).

A **suppression record** prevents a deleted managed memory from returning on
rescan. A **source lease** says a successful document scan is recent enough for
retrieval; it does not make old test results recent. **Controls** is deterministic
local review/lookup, while the inactive **Project Assistant** would generate
answers only after separate approval and validation.
