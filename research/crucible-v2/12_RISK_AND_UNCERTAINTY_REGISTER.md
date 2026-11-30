# 12 — Risk and Uncertainty Register

**Scales:**
- **P** (probability): L < 20%, M 20–50%, H > 50%.
- **I** (impact on the submission): L, M, H.

Status is as of 18 Nov 2026.

## 1. Uncertainties (things we do not know yet)

| ID | Uncertainty | Why it matters | How and when resolved | Default assumption |
|---|---|---|---|---|
| U1 | Supplied repo: language, size, test runtime, licence, history | Determines the LanguageAdapter, timings and the contract style | Explainer, 19 Nov | Python + pytest, snapshot without history |
| U2 | Whether organisers pin the Harbor version or require `check`/`lint` compliance | Packaging template | Explainer / support email | 0.26.0, lint-clean |
| U3 | API budget and any organiser-provided credits | Model choices, experiment N, agent benchmark | Team decision, 19 Nov | Small (tens of USD); plan for N = 8–12 |
| U4 | Whether claude-code inference works under `[agent] allowlist, allowed_hosts=[]`, including the OAuth path | Agent benchmark feasibility | One paid smoke test (~US$0.5) after the budget is set | Works with an API key via auto-allowed `api.anthropic.com` [SRC]; OAuth unknown |
| U5 | Whether a non-root `[agent] user` works with the repo image and the collect hook | Tamper mitigation | Spike, D3 | Works with `chown` in the Dockerfile |
| U6 | Yield of certified tasks per seed on the supplied repo | Task count | Run #1, D9 | 30–60% (RH SWE-bench saw ~7% in a harder setting) |
| U7 | Per-task cost and wall time | Budget, roadmap | Ledger after the first 3 tasks | US$0.5–2, 10–25 min [EI] |
| U8 | Whether `regrade` will keep accepting edited artifacts in future versions | Replay grading | N/A (pinned) | Works at 0.26.0 [EX] |
| U9 | What SWE-ABS does in detail beyond its abstract and README (holdout? per-test attribution?) | Novelty wording | Read §3–4 of the paper, D3, 1 h | Assume more overlap, not less |
| U10 | Judges' familiarity with mutation testing | Demo framing | — | Explain with "wrong twin" language |

## 2. Risks

| ID | Risk | P | I | Mitigation | Trigger / owner |
|---|---|---|---|---|---|
| R1 | The supplied repo is not Python, or not unit-testable | M | H | LanguageAdapter boundary; switch Tier 1 language; CLI-level contract examples | 19 Nov |
| R2 | The supplied repo's suite is slow (> 5 min) or flaky | M | H | Coverage-based test slicing for P2P; flaky quarantine; mutation runs only feature tests + touched regression tests | D2 |
| R3 | LLM contracts are low quality (vague rules, wrong example values) | M | H | Deterministic validator; reviewer checks values; alt-reading probe; human sample; reject rather than ship | D5 |
| R4 | Near-miss generator produces mostly invalid near-misses (multi-requirement, crashes) | M | M | Validity checks; procedural stubs and operators guarantee a floor; report invalid share | D7 |
| R5 | Test repair overfits discovery mutants | H | M | That is exactly why the holdout exists; report discovery vs holdout gap as a finding | D8 |
| R6 | Holdout leakage through shared code paths or prompts | L | H | Sealed hashes; prompt builder refuses `holdout/`; unit test | D8 |
| R7 | Docker resource exhaustion (7.75 GiB VM shared with other containers) | M | M | `-n 2`; one warm container per task; label and prune only Crucible images; never touch other projects' containers | ongoing |
| R8 | Disk exhaustion (21 GB of existing build cache, 41 GiB free) | L | M | Monitor `docker system df`; prune only `crucible.*`-labelled images and cache | weekly |
| R9 | API budget overrun | M | H | Hard budget in the ledger; Batch API; Haiku for volume roles; record/replay cache avoids repeat spend | 22/26/30 Nov checkpoints |
| R10 | Harbor behaviour differs between the docs and 0.26.0 (already seen 3 times) | H | M | Pin; rely only on [EX] behaviour; regression-test our templates against Harbor in CI | ongoing |
| R11 | The verifier can still be subverted by code under test (same process) | L | M | Unprivileged run, root-side JUnit parse, protected paths, expected-id set; state the residual risk | — |
| R12 | The baseline is criticised as a straw man | M | M | Same model, same budget, same hardened verifier, self-repair round; publish its prompt | D12 |
| R13 | Acceptance examples (human) are biased toward Crucible's contracts | M | M | Written from the *seed description* before either arm runs; hashed | D12 |
| R14 | Experiment shows no difference or Crucible loses | M | M | Report honestly; it is still evidence. The per-requirement evidence stands on its own | D14 |
| R15 | Over-specification: contract examples make tests reject valid alternative solutions | M | H | `non_goals`; trace check; correct-rejection metric with team-written alternative implementations | D13 |
| R16 | Live demo failure (network or API) | M | M | `--replay` mode; recorded video | D17 |
| R17 | Scope creep (Tier 3 work before Tier 1 exit) | H | H | Dated scope triggers (`10` §3); cut list | every check |
| R18 | A secret is leaked into the repo or the ledger | L | H | `.env` gitignored; ledger stores hashes, not keys; pre-commit secret scan (`gitleaks`) | D1 |
| R19 | Telemetry sends job metadata to PostHog | H (default on) | L | `HARBOR_TELEMETRY=off` everywhere | D1 |
| R20 | Novelty challenged by judges who know SWE-ABS | M | M | Cite it first, and state the specific differences | demo |

## 3. Known limitations to disclose (draft of `LIMITATIONS.md`)

1. Adequacy is relative to the generated wrong-implementation population. No completeness is claimed.
2. Most artifacts, including the contract, the tests and the near-misses, are LLM-generated. The independent checks are the human sample, the human acceptance examples and the procedural holdout.
3. "Unresolved" mutants may be truly equivalent or may be missed faults. We cannot tell them apart in general.
4. The tasks are new features on a possibly public repo. That repo may be in training data; the features are not.
5. Small N in every experiment. Confidence intervals are wide.
6. Python/pytest only, unless stated otherwise.
7. The verifier hardening has a residual in-process risk.
8. Replay grading relies on undocumented regrade behaviour at Harbor 0.26.0.
