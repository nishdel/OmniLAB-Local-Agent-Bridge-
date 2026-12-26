# Repository comparison — 2026-10-29

These are observed small-task results, not a general model ranking or a subscription-cost calculation. Failed attempts are retained. The complete dedicated Codex supervisor session and explicitly parent-linked automatic approval-review sessions are included. Shared environment and benchmark preparation are reported as setup overhead, outside both task arms.

## Method

All worktrees start at `a0b213ed787cb2bb488893a54d0c0e09dce42619`, based on source `0196f3f2d1a00c9edf204ad988ee36f93c906bd3`. Protected acceptance SHA-256: `7e5e670a27a236c975a5df331b6acc44d95177d4249f7caa916983d2e06b601e`. Each arm has a fresh Codex session, separate Git worktree, identical requirements and acceptance; no earlier arm solution is supplied. Failed preparation is retained separately.

Codex CLI 0.163.0-alpha.10.2 uses the configured `gpt-6-astra` / `xhigh` in both arms. That is a configured model identifier, not an immutable provider model build. B uses the existing OpenHands SDK 1.53.0, Qwen3.8 27B Q4_K_M and Ollama 0.40.11 on the same RTX 3060 / 32 GB host. Each response checks the exact model/template/runner configuration. Context 65,536, output 1,536, GPU layers 28, draft 4, thinking off; 8 requests, 2 repairs, 2 attempts, no transport retry, 30-minute attempt and 15-second test limits.

The operator granted exact task contracts after the accepted SDK compatibility probe; broad pilot/category routing remains disabled. Existing networkless containers, protected tests, memory/GPU stops, cancellation and candidate acceptance gates apply. The private wrappers only call existing Contract, TaskStore, executor, review, integration and usage APIs; they are not a new production orchestration service.

To reproduce on this host, use the retained private manifest and immutable acceptance file in `data/modernization-20261029/repository-trials-v2`. Prepare a new named suite with fresh worktrees at the recorded revision; never reset or reuse a completed trial. Run each dedicated A/B session with `run_trial.py`, inspect and accept or reject the exact B candidate through `local_trial.py`, then run `collect_trial.py` and `write_comparison_report.py`. Completed receipt directories are protected against reuse. Record new script hashes and model/runtime identities, and keep the qualified executor package fixed until all its jobs finish. The existing public contract/review/integration CLI remains the supported implementation interface; these machine-specific experiment wrappers are retained evidence, not an alternative service.

## Recorded attempts

| Trial | Accepted | Cloud tokens | Cached subset | Local tokens | End-to-end seconds | Codex corrections |
|---|---:|---:|---:|---:|---:|---:|
| counter-validation-r1-A | yes | 178,163 | 154,240 | unavailable | 88.7 | 0 |
| counter-validation-r1-B | no | 327,306 | 292,864 | unavailable | 113.1 | 0 |
| counter-validation-r2-A | yes | 189,622 | 157,696 | unavailable | 102.0 | 0 |
| counter-validation-r2-B | yes | 1,734,064 | 1,647,488 | 72,051 | 995.7 | 0 |
| numeric-config-r1-A | yes | 250,545 | 220,672 | unavailable | 111.5 | 0 |
| numeric-config-r1-B | no | 2,093,559 | 2,032,896 | 78,903 (partial) | 952.9 | 0 |
| numeric-config-r2-A | yes | 267,240 | 212,352 | unavailable | 132.6 | 0 |
| numeric-config-r2-B | no | 1,734,114 | 1,662,208 | 39,197 | 945.7 | 0 |
| stream-ties-r1-A | yes | 206,866 | 186,112 | unavailable | 92.0 | 0 |
| stream-ties-r1-B | no | 2,983,240 | 2,898,688 | 87,474 | 1670.9 | 1 |

No local receipt in an A arm is shown as unavailable rather than a fabricated provider counter. A performs no local delegation. Codex corrections count explicit diagnostic local retries; ordinary planning/review and direct implementation are included in the cloud session cost. No human intervened inside these trial sessions.

The first counter-validation B trial failed before inference because the private wrapper requested an unsupported sandbox suffix. The validator rejected it; no candidate or source change occurred. The wrapper was corrected to use the existing supported `baseline` suffix and repetition two used a fresh worktree. This infrastructure failure and its cloud overhead remain in the table; it is not a Qwen quality failure.

The stream-ties B trial failed independent review after its one permitted retry. Its first candidate raised TypeError for unknown sources; the retry initially failed a terminal test, revised its implementation, and passed the protected test. Broader review then found that two unknown-source lexical tie cases still selected the wrong winner. The final candidate was rejected and never integrated. This is observed local test/fix iteration, but not successful task completion. The protected test was incomplete for the full requirement; its weakness and both local attempts remain in the evidence. The correct A baseline was subsequently adopted into development with explicit Codex authorship, outside arm B.

The first numeric-config B trial stopped after seven measured responses when the conservative whole-prompt byte bound required capacity of 67,411 against the unchanged 65,536-token limit; this was not a measured tokenizer overflow. Local testing also reported an unavailable `localagentbridge.inference` import. The private harness had checked the full-repository baseline, masking a dependency missing from the restricted agent snapshot. No candidate hash or protected candidate verification was produced; no retry or integration occurred. This is an operational/context failure, not isolated evidence of model correctness. The seven receipts total 78,903 local tokens. The rejected request has unknown usage, so the complete local total is unavailable and the known subtotal is explicitly partial. The accepted A patch was integrated separately into development; it does not turn B into a success. Repetition two adds that exact existing read-only dependency and checks the same declared file surface before inference; model/context/tool/retry limits and protected requirements are unchanged.

The repeated numeric-config B trial produced a candidate and passed its worker-side protected test, but independent verification rejected a checkpoint binding mismatch. The private wrapper had reused the executor baseline operation for a smaller dependency-preflight snapshot. No candidate was accepted or integrated. This harness failure is retained, not counted as model success or proof of incorrect code. After the trial ended, preflight received a separate owned operation ID; model-free Docker checks verified both file surfaces and checkpoint replay while preserving the failed checkpoint. The inference reservation was reconciled only after independent evidence showed the executor ended, owned containers stopped and Ollama unloaded. No safety gate was bypassed and no extra model trial was used to replace the failure.

## Matched accepted pairs

| Task / repetition | A cloud tokens | B cloud tokens | A minus B | Change relative to A |
|---|---:|---:|---:|---:|
| counter-validation / 2 | 189,622 | 1,734,064 | -1,544,442 | -814.5% |

A negative difference means the hybrid used more cloud tokens. Cached input and reasoning are subsets, never added twice. These counters are not invoices. The repeated inspection, waiting, tool-output and review turns are included; the receipts retain evidence for diagnosing supervision overhead. No monthly savings, bill savings or general reliability claim is established.

## Observed reliability

For the accepted counter-validation pair, subtracting the reported cached-input subset leaves 31,926 A tokens and 86,576 B tokens (input excluding cache plus all output). Both total tokens and this narrower quantity increased. Neither quantity maps directly to a subscription quota or monetary charge.

These denominators count complete trial sessions, including infrastructure failures. They are a small selected sample, not estimates of general completion probability. A failed B arm does not produce an equivalent-work savings comparison.

| Workflow | Accepted / completed | Cloud tokens, all attempts | Local known subtotal |
|---|---:|---:|---:|
| A | 5 / 5 | 1,092,436 | unavailable |
| B | 1 / 5 | 8,872,283 | 277,625 |

## Scope and remaining work

10 completed trial sessions have been collected. Other prepared repetitions remain unrun unless shown above. Completion and acceptance are distinct; an accepted local candidate is independently retested after integration.

C (Strata/Qwen) is not run: the installed disabled Strata path still lacks qualified supervision/resource/cancellation behavior, and its Flash-Next Coder IQ1_M configuration differs from dense Qwen27. A same-model comparison would need separately validated compatible artifacts and runtime boundaries. Keep Strata optional and disabled; no Qwen improvement or safe default enablement has been demonstrated.

D (direct OpenHands/OpenCode) is optional and unrun; an equivalent restricted independent path is not yet qualified on this machine. Do not install another service merely to fill the diagram.

Preserve direct Codex for small work where local handoff/review costs dominate. Keep OmniLab contracts, safety gates, evidence and the single local monitor. Avoid compulsory advisory calls or a second planner. Broader local routing should depend on further equivalent measured results, not the fact that a model can produce a passing patch.

Private manifests, original receipts, parent-session provenance, patches and test evidence are retained in the existing workspace modernization directory. See [current architecture and gates](../LOCAL-FIRST-STATUS.md) and [monitor operations](../BROWSER-MONITOR.md).
