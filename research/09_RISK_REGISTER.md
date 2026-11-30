# 09 — Risk Register

Scale: Likelihood (L) and Impact (I) each run 1–5. Score = L × I. **Owner** uses the roles in 08.

## Technical risks

| ID | Risk | L | I | Score | Mitigation | Trigger / early signal | Owner |
|---|---|---|---|---|---|---|---|
| T1 | The supplied repo's test suite is slow (> 5 min) | 3 | 4 | 12 | Coverage-selected P2P subsets; mutants run against feature tests only; parallel containers; full suite only for final P_ref and sabotage | Baseline runtime on 20 Nov | C |
| T2 | The supplied repo is in a language where our tooling is weaker (e.g. Java or Go) | 2 | 4 | 8 | Generic textual mutators; tree-sitter covers many languages; native mutators only where they exist; LLM handles language-specific scaffolding | Repo language on 19 Nov | C |
| T3 | The LLM implementer fails often on the real repo | 3 | 4 | 12 | Small features (5–150 LoC); Claude Code as implementer, escalating to Opus; repair loop; **ablation fallback mode** (FeatureBench-style) still gives certified tasks | Implementer success < 40% in batch #1 | B |
| T4 | Equivalent mutants distort the mutation score | 4 | 2 | 8 | Probe-based filter; report raw and filtered; 10% hand audit disclosed; RKR (near-misses validated as different) is the primary gate, not MS | Audit disagreement > 20% | C |
| T5 | Near-miss generator produces implementations that also break other requirements, or that are actually correct | 3 | 3 | 9 | Validate that each near-miss differs from P_ref on probes *related to R_i*; a different model from the test author; label "near-miss quality" in the evidence | Many near-misses fail compile or probes | C |
| T6 | Tests over-specify (check incidental behaviour) | 3 | 3 | 9 | Contract-only test author; G7 traceability; G8 independent solution must pass; `harbor check` rubric | G8 failures with a "spec" verdict | B |
| T7 | The separate-verifier artifact flow doesn't fit code tasks cleanly | 2 | 4 | 8 | Day-2 spike; fallback to shared verifier with a non-root agent user (`[agent] user`) and reward-file reset **[VF]** | Spike result on 18 Nov | A |
| T8 | Flaky Docker or test infrastructure on macOS | 2 | 3 | 6 | Pinned images; 3× reruns; quarantined flaky tests; Linux cloud sandbox (Daytona or Modal via Harbor `-e`) as an emergency path | Rerun mismatches | A |
| T9 | Disk exhaustion (43 GB free) | 3 | 3 | 9 | One base image shared by all tasks; prune dangling layers daily; no local model weights | `df` < 15 GB | A |
| T10 | Harbor breaking changes (the CHANGELOG shows frequent ones **[VF]**) | 2 | 3 | 6 | Pin 0.26.0 (or the organiser's version); adapter layer; CLI rather than internals | Organiser spec names a different version | A |

## Competition-specific risks

| ID | Risk | L | I | Score | Mitigation | Owner |
|---|---|---|---|---|---|---|
| C1 | The interface spec diverges from public Harbor (custom fields, forbidden features) | 3 | 4 | 12 | Packager is template-driven; adapt within a day; keep the evidence outside the task if the format restricts it | A |
| C2 | Judges don't run the code; they only read it | 4 | 3 | 12 | Evidence is pre-generated and readable (MD, CSV, HTML); a 3-minute demo video; one-page "how to verify our claims" | D |
| C3 | Judges think it is "too complex" | 3 | 3 | 9 | The demo shows **one** task story end to end; complexity lives in the appendix; the gate table is the single mental model | D |
| C4 | A competitor uses the same idea (mutation testing is well known) | 2 | 3 | 6 | Our edge is breadth plus rigour plus honesty: requirement-level near-misses, regression adequacy, distinctness, the naive-vs-certified experiment | All |
| C5 | Submission format surprises (video length, PPT required) | 3 | 2 | 6 | Prepare deck, video and repo by 3 Dec | D |
| C6 | The track decision proves wrong after the 19 Nov explainer | 2 | 5 | 10 | Explicit switch triggers (02 §5); a documented Track 2 fallback (T2-B) | All |
| C7 | The team overruns scope and misses the deadline | 3 | 5 | 15 | Strict P0/P1/P2; freeze on 3 Dec; submit on 5 Dec; daily evidence commits | All |

## External dependencies

| ID | Dependency | Risk | Mitigation |
|---|---|---|---|
| E1 | Organiser model API (U-3, U-4) | Small quota or no code-capable model | Ledger and caps; cheap models for drafts; Batch API; our own fallback budget (agree a team cap in advance) |
| E2 | Claude Code access | Subscription only, no API keys | Harbor's claude-code agent supports `CLAUDE_CODE_OAUTH_TOKEN` **[VF]** |
| E3 | Docker Hub / PyPI availability | Transient outages | Cache images locally; `uv` lockfile; pre-pull the base images |
| E4 | Supplied repo release date | Late release (after 19 Nov) | Build everything on the stand-in repo first; the pipeline is repo-agnostic |

## Unknowns (from 01 §10) and how each is resolved

| Unknown | Resolution plan | Deadline |
|---|---|---|
| U-1 repo, U-2 interface spec, U-3 models | Explainer and portal; email support if missing | 20 Nov |
| U-4 usage limits | Ask support; measure our burn rate on day 1 of use | 21 Nov |
| U-5 submission format, U-10 time zone | Ask support | 25 Nov |
| U-7 judges running code | Assume no; optimise for readable evidence plus a replayable toy run | — |

## Ethical and integrity risks
- **Manual edits presented as automatic.** Forbidden. Everything goes in `MANUAL_INTERVENTIONS.md`.
- **Cherry-picked results.** Publish the full funnel, the rejected tasks, the negative findings and the experiment threats to validity.
- **Committed secrets.** `.env` is git-ignored and the `gitleaks` pre-submit check runs. The FAQ typo (I-1) is not followed.
- **Licence of the supplied repo or stand-in repo.** Check it before redistributing derived tasks.
