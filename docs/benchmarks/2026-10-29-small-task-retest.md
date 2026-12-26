# Small-task retest — 2026-10-29

The expanded bounded profile is implemented and its model-free harness passes.
The live retest is **resource-blocked**: the first Qwen request stopped at the
existing sustained RAM floor before a complete response. No local candidate,
accepted local implementation or cloud-token saving was produced by this retest.
The remaining repetitions were not run. This does not establish Qwen's coding
quality or general reliability.

## Frozen experiment

Reuse the existing `bounded_fix` fixture in `scripts/comparison_fixtures.py`:
fix `bucket_counts`, half-open bucket boundaries, strictly increasing edges,
out-of-range exclusion and input preservation. One source file is editable;
protected acceptance adds 200 deterministic cases with seed `20261029`.
No external dependency, prior solution or other trial is exposed to the local
worker. All trial worktrees start from the same three-file tree and revision
`4ccbfa63242fb8504759f81f6172b19a778aeda9`; acceptance SHA-256 is
`622a12a6f227784287ffc3c86b6e29c8055b8ceb6aecd3f29c5b3c6427fee167`.
The implementation source baseline is `ffe605d`.

The intended order is A1, B1, B2, A2, A3, B3, with fresh worktrees and dedicated
cloud sessions. A implements directly. B uses a dedicated planning/submission
session, a local host process for execution/waiting, then a separate independent
review session. Codex cannot repair B code. Whole planning and review sessions,
including explicitly parent-linked approval-review sessions, are charged to B.
Shared preparation is separate; no fraction of a shared cloud turn is allocated.

The experimental profile permits 32 model calls, 8 SDK error-repair cycles,
one implementation attempt and 3,600 seconds. The schema now permits these finite
repair/time ceilings; existing profiles still reject per-job widening. Production
defaults and original configuration files were not changed. Higher ceilings are
an opportunity to iterate, not evidence that a model can use the entire budget.

The unchanged runtime is Ollama 0.40.11, OpenHands SDK 1.53.0 and Qwen3.8 27B
Q4_K_M, with 65,536 context, 1,536 output, 1,024 context safety reserve, 28 GPU
layers, draft 4, thinking off and temperature zero. Exact model digest:
`aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813`.
The frozen Docker image is
`sha256:b0ec53df107bdbb7b9df9c397ee56d4f7f74bc49d6e6550b16ca6f23e5748090`.
Codex CLI 0.163.0-alpha.10.2 is explicitly configured as `gpt-6-astra`, `xhigh`.
The workstation has approximately 32 GiB RAM and an RTX 3060 with 12 GiB VRAM.

Networkless Docker, declared paths, protected tests, exact test commands,
2 GiB/no-swap container memory, 2 CPUs, 128 PIDs and 15-second tests remain.
Host admission requires 6 GiB available; stop thresholds remain below 2 GiB
immediately or below 3 GiB for 15 seconds. GPU ceiling remains 11,776 MiB.
No Strata path, installation, silent fallback or new model was enabled.

## Preflight and retained failures

Real Docker/SDK scripted fixtures verified read/edit/test/finish, expected failing
baseline, passing independent verification, exact-hash review/integration,
checkpoint replay, changed-input rejection, failed acceptance refusal, cancellation
during the mailbox wait and owned-container shutdown. These are synthetic checks,
kept in a separate store; they are not local-model successes or measured tokens.

Preflight exposed a fixture-builder bug: `GIT_INDEX_FILE` leaked into worktree
creation. The disposable indexes were repaired only after verifying every source
byte and revision was unchanged; the temporary index no longer propagates.
An initial assertion also incorrectly required stopped containers to disappear;
the existing runtime retains inspection metadata after stopping. The corrected
check independently verifies that the owned executor is no longer running.
All failed preflight logs remain available privately.

Series 1 then stopped before local submission: the fresh Codex sandbox could not
write the controller lock. Its host-side preflight had not covered this boundary.
The failed attempt and cost were preserved. Series 2 uses approval for the exact
helper command, without broadening filesystem or Docker permissions. A real fresh
Codex model-free permission probe passed before repeating the Docker preflight.

## Observed trials

Cloud totals below include input and output, including cached input as reported.
Cached and reasoning counters are subsets, not extra tokens to add again.

| Series / arm | Result | Cloud tokens | Local tokens | End-to-end seconds |
|---|---|---:|---|---:|
| 1 / A1 | Accepted direct implementation | 73,103 | No local dispatch | 27.9 |
| 1 / B1 | Submission permission failure | 55,160 | No local dispatch | 32.0 |
| 2 / A1 | Accepted direct implementation | 69,808 | No local dispatch | 34.1 |
| 2 / B1 | Sustained host RAM stop; independently rejected | 153,263 | Unknown: one interrupted request | 307.8 |

Series 2 B includes both complete cloud supervisor sessions and two linked
approval-review sessions. No human intervention, mid-attempt Codex intervention,
local retry or cloud repair occurred. The local executor reached zero completed
responses, zero tools and zero candidate patches. Its interrupted usage record
has missing counters, not fabricated zeros. Its baseline test failed as intended;
candidate verification was not run.

The dedicated permission preflight adds **43,122 measured cloud tokens**, including
its linked approval review, as shared evaluation overhead. These four arms plus
that preflight total **394,456 reported cloud tokens**. Parent conversation work,
benchmark development and other shared setup are not allocated into the pairs;
this is not a complete all-project cost total. Subscription/billable costs are
unavailable and no monetary saving is inferred.

Only one live pair ran in each series. There is no valid three-pair median or
accepted-local comparison. Do not pool the stopped series into a replacement
success series or report a quality success rate from these resource/harness
failures. The [earlier three-task comparison](2026-10-29-local-first.md) remains
separate historical evidence.

## Resource and context evidence

The 89 host samples for Series 2 B show 16.124 GiB available at admission,
a minimum of 2.731 GiB and nine samples below 3 GiB. Peak GPU usage was
10,285 MiB, below its unchanged ceiling. The controller reported the sustained
whole-host RAM stop. This is a current-load limit, not proof that the model never
fits on this workstation; earlier successful runs had different free memory.

Offline reconstruction of the saved request through the frozen native conversion,
with network forbidden by a mock transport, gives 26,593 serialized UTF-8 bytes:
15,473 system-message bytes, 1,924 user-message bytes and 8,947 tool-definition
bytes, plus serialization overhead. Reserving 1,536 output and 1,024 safety tokens
gives a conservative capacity bound of **29,153 / 65,536**. It was admissible.
This is a byte-based bound, not a tokenizer measurement. Actual prompt/output
tokens are unavailable because the provider response was interrupted.

The owned Docker executor stopped. Ollama subsequently unloaded naturally;
independent empty model inventory and stopped-executor evidence allowed the
pending reservation to be reconciled. No shared service was killed, model forced
to unload, gate weakened or inference restarted.

## Outcome and next admission

Preflight is worth doing, but must cover the real cloud permission boundary as
well as the Docker execution path. The small task removed dependency/snapshot
ambiguity. It also showed that increasing calls, repair cycles and time cannot
compensate for insufficient RAM headroom. Increasing context would not address
this observed blocker.

Keep direct Codex as the default and local implementation explicitly scoped.
Before another live series, recover materially more free RAM and recheck the
unchanged profile, or separately qualify a smaller model/context configuration.
The static 6 GiB admission floor should be evaluated against the observed model
working set before broad routing; this retest did not change it. Do not run the
remaining pairs under changed resource conditions and present them as the same
series. Strata remains optional and disabled, with no new comparative evidence.

The existing loopback dashboard at `http://127.0.0.1:4318/` includes both retained
series. Its launcher and restart procedures remain in the
[monitor guide](../BROWSER-MONITOR.md). Private evidence directories
`data/retest-small-20261029` and `data/retest-small-20261029-v2` retain manifests,
frozen runtime hashes, preflight results, exact prompts, receipts, patches,
resource samples, failed costs and cleanup evidence. They are excluded from public
source exports. No independent orchestration or knowledge service was added.

Validation: **733 passed, 42 skipped** in the complete source suite, including the
new profile-ceiling tests; Ruff, generated documentation checks and public-source
privacy audit passed. The experimental noneditable wheel/sdist passed source and
asset parity, private-path exclusion and retained-store upgrade checks. Native
resource-blocked execution is reported separately from these passing checks.
