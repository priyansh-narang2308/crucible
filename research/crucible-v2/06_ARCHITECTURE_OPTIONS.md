# 06 — V2 Architecture Options

We compare four architectures on the rubric, risk and our constraints:
- 17 days;
- Docker VM with 7.75 GiB;
- no CUDA;
- an unknown API budget;
- an unknown supplied repo.

## Option A: "V1-Plus" (keep the full gauntlet, fix the bugs)

- **Shape:** the V1 pipeline with all ten gates. Every red-team correction is applied on top:
  - dual-blind generation retained as a pipeline stage;
  - equivalence probes;
  - G8 agent solvability per task;
  - sabotage RA as a gate;
  - footprint and cross-execution variation.
- **Strengths:** the most comprehensive story, and every V1 promise is kept.
- **Weaknesses:**
  - the most moving parts (about 10 gates × repairs);
  - the highest API cost (G8 agent run per task);
  - the slowest iteration;
  - the hardest to explain in 6 minutes.
  - Dual-blind adds cost without the independence it claims.
  - The risk of finishing nothing end-to-end on the supplied repo is real.
- **Fit:** criterion 2 high *if* it finishes; criterion 1 at risk; criterion 4 penalised for "sensible scope".

## Option B: "Contract-first certifier" (RECOMMENDED)

- **Shape:**
  ```
  repo profile → seed features → executable contract (author → alt-reading probe → independent review)
               → reference + tests (information-flow policy)
               → S1 Harbor oracle/nop + baseline
               → S2 attributed requirement witnesses (discovery near-misses + stubs, ≤2 repairs)
               → freeze → S3 sealed holdout adequacy + regression provenance
               → P hardened Harbor package + certificate.json/REPORT.md
  ```
- **Strengths:**
  - Four stages. Each answers one rubric phrase:
    - "tasks are solvable; reference implementations pass" → S1;
    - "feature tests detect missing or wrong behaviour" → S2 + S3;
    - "regression checks protect existing functionality" → S3-E;
    - "vary behaviour, rules or interactions" → profile;
    - "clear, achievable requirements" → S0.
  - The contract is the single source of truth for the instruction, the tests and the near-miss validity.
  - The holdout gives an honest, falsifiable headline number.
  - Mutation runs in a warm container loop, so it is cheap.
- **Weaknesses:**
  - The contract format constrains the kinds of features. API-level behaviour works well; UI or I/O-heavy features work less well.
  - Depends on LLM quality for the contract.
  - Most of the evidence still comes from LLM-generated artifacts. The human sample and the holdout are the mitigations.
- **Fit:** criteria 1, 2, 3 and 4 all strong; criterion 5 good (simple story: "every requirement has a wrong twin that the tests catch, measured on twins the tests never saw").

## Option C: "Verifier auditor" (certify, don't generate)

- **Shape:**
  - Crucible takes *existing* Harbor tasks (adapted from FeatureBench or SWE-smith, or hand-made) and audits them: per-requirement witnesses, holdout mutants, and a tamper matrix.
  - Tasks are strengthened the way SWE-ABS does it.
- **Strengths:** the least generation risk, a strong evidence story, and it is cheap.
- **Weaknesses:**
  - **It does not meet the Track 1 brief.** The brief is to "build one reusable strategy for generating realistic feature-development tasks" on the *supplied* repo.
  - Close to SWE-ABS, so low originality.
- **Fit:** fails criterion 1's core requirement. **Kept only as a Tier 3 `crucible audit` subcommand**, which reuses the same S2/S3 code on external tasks to show that the method generalises.

## Option D: "Adversarial agent arena"

- **Shape:**
  - Generate tasks, then run *real* coding agents (claude-code with several models) plus an exploit agent against them.
  - Agent failures and exploits are mined to strengthen the tests (Terminal-Bench style).
- **Strengths:**
  - Realistic wrong implementations, produced by agents rather than mutators.
  - Gives benchmark numbers directly.
- **Weaknesses:**
  - Expensive (agent runs at roughly US$0.3–3 each [EI]) and slow (minutes per run).
  - Needs the claude-code network path, which is [UV].
  - Results depend heavily on which agents are run.
  - Agent failures are mostly *incomplete* solutions, not *near-misses*, so they say little about specific requirements.
- **Fit:** criterion 5 strong if the budget exists. Otherwise high risk. **Reduced to a small Tier 2 benchmark**: one or two agent configurations, used as advisory solvability evidence and as an extra *natural* holdout set of wrong implementations (agent submissions that fail, reviewed).

## Scoring (our judgement; 1–5, higher is better)

| Criterion (weight) | A V1-Plus | **B Contract-first** | C Auditor | D Arena |
|---|---|---|---|---|
| 1 Implementation and repeatability (25%) | 2 | **4** | 3 (but off-brief) | 2 |
| 2 Validity evidence (25%) | 4 | **5** | 4 | 3 |
| 3 Meaningful variation (20%) | 3 | **4** | 2 | 3 |
| 4 Originality and judgement (15%) | 2 | **4** | 2 | 3 |
| 5 Impact and communication (15%) | 3 | **4** | 3 | 4 |
| **Weighted** | 2.85 | **4.25** | 2.90 | 2.90 |
| Delivery risk | High | **Medium** | Low | High |
| API cost | High | **Low–medium** | Low | High |

The scores are our judgement and show *relative* fit; they are not measurements. Option C is scored 3 on criterion 1 for engineering, but it **fails the brief's input requirement** and so cannot be the main submission.

## Decision

**Option B**, plus two pieces borrowed from the others:
- C's audit mode, as Tier 3 reuse;
- D's real-agent runs, as a small Tier 2 benchmark and a natural holdout.

From A we drop:
- dual-blind-as-independence;
- equivalence-by-probe;
- G8 as a gate;
- sabotage RA as a gate;
- two-language first-class support.

**What would change this decision:**
- If the supplied repo has no API-level surface (for example, it is a CLI or a web UI with only end-to-end tests), the contract examples become CLI invocations plus expected stdout or files. B still works, but the near-miss harness gets harder. Re-plan on 19 Nov.
- If the organisers grant generous API credit and the claude-code smoke test passes, grow D's benchmark share in Tier 2.
