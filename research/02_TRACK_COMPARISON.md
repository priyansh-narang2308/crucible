# 02 — Track Comparison

Both tracks are judged on the **same five weighted criteria**. This document compares the *best realistic concept* in each track (T1-A Crucible and T2-A CircuitSight / T2-B EgressLens), then looks at execution risk, competitor dynamics and ceiling separately.

---

## 1. What each track really asks for [RC]

| Dimension | Track 1: Coding Task Factory | Track 2: Visual Task Factory |
|---|---|---|
| Input | **Supplied repo + Harbor interface** (not yet released) | Our own choice of image family |
| Ground truth | Hard. Tests are code, and code can be wrong or weak | Easy by construction (the renderer knows the answer); the organiser's example gives the trick away |
| Validity challenge | *Adequacy*: do the tests reject wrong implementations? *Solvability*: is the task specified well enough? | *Evidence sufficiency*: do the pixels carry the answer? *Necessity*: is the image actually needed? |
| Where differentiation lives | Validation rigour and behavioural variation | Domain choice, perceptual checks, and quality of findings |
| External dependencies | Repo language and test speed, Docker, coding-agent runs | VLM APIs (which models, how much quota) |
| Compute | Docker containers, many test runs (CPU) | Light rendering; many VLM calls |
| Commercial relevance to Innodata | Very high: agentic code evaluation and RL-environment data | High: multimodal evaluation data and physical-AI data |

**Commercial relevance [EI, grounded in VF]:** Innodata's site advertises "agentic code evaluation" and "physical AI / computer vision" services. Both tracks match its business. Track 1 matches a market that is currently very hot: SWE-smith, R2E-Gym and FeatureBench are recent flagship papers, and Harbor is the de-facto format for agent RL environments.

## 2. Head-to-head on the official rubric

| Criterion (weight) | T1-A Crucible | T2-A CircuitSight | T2-B EgressLens | Why |
|---|---|---|---|---|
| Implementation (25) | 8 | 8 | 8 | T1 depends on a repo we don't have yet. T2 has full control but its VLM harness depends on quota |
| Validity (25) | **10** | 9 | 8 | Crucible's validity is *measured* (kill matrices). T2 validity is mostly by construction plus perceptual checks |
| Variation (20) | 9 | 9 | 8 | Both can vary relations and rules. Crucible *proves* distinctness by cross-execution |
| Originality (15) | **9** | 6 | 7 | Circuit and floor-plan VQA have prior art. Requirement-level adequacy certification for *new-feature* tasks is not standard in the benchmarks we reviewed |
| Impact (15) | 9 | 8 | 9 | Both are strong. T1 is directly sellable as RL-environment QA |
| **Weighted** | **9.00** | **8.15** | **8.00** | |

## 3. Execution risk (kept outside the score)

| Risk factor | T1-A Crucible | T2 best | Comment |
|---|---|---|---|
| Technical feasibility | Medium-high | High | Crucible has more moving parts |
| API / model availability | Medium. Needs an LLM for generation; agent benchmarks are optional extras | **Low-medium**. Findings *require* several VLMs, and the rubric grades "quality of findings" | U-3 / U-4 hurt T2 more |
| Hardware / resources | Docker on 43 GB free disk; acceptable | Trivial | |
| External dependency | **Repo released by organisers (~19 Nov)** | None | The biggest T1 risk |
| Time to working prototype | 4 days (by 21 Nov) | 2 days | |
| Demo reliability | Medium. Docker builds and LLM latency → pre-built images and cached runs | High | |
| Independent validation available | Yes, through execution | Yes, through construction | |
| Ability to show originality | **High** | Medium | |
| Probability of executing to plan | ~0.70 | ~0.85 | **[EI]** subjective estimates |

**Naive expected value** (weighted score × P(execute)): T1 ≈ 6.3; T2-A ≈ 6.9. Taken alone, this favours Track 2. We do not decide on this number, for the three reasons below.

## 4. Why the expected-value view is the wrong lens for *first place* [EI]

1. **Winning is a tournament, not an average.** First place needs the highest *ceiling* among roughly 10–15 finalists, and the downside only needs to be bounded. Crucible is **staged**:
   - Gates G0–G4 (lint, build, oracle, nop, P2P regression) produce a solid, valid Track 1 submission by about 24 Nov, comparable to a good competitor.
   - Gates G5–G8 and the variation analytics lift it towards the ceiling.
   - So in Crucible's failure mode we still submit a credible entry. This raises the effective P(credible submission) well above 0.70.
2. **Competitor density compresses Track 2's validity advantage.** The organiser's bar-chart example hands every Track 2 team "the generator knows the answer". The *median* Track 2 team will therefore score reasonably on validity, and the spread at the top will come down to domain, polish and model findings. Those are areas where we have **no structural edge**, and where findings depend on API quota we don't control.
3. **In Track 1, the median competitor will be T1-G:** LLM-written tests, run once, with a "pass" claimed. The rubric explicitly rewards what that approach lacks ("show tests catch missing or incorrect behaviour"; "regression checks protect existing functionality"). Executable adequacy evidence is **rarer, harder to copy in 17 days, and directly scored**. This is the opportunity the brief asks for: "the one other teams are least likely to recognise".

## 5. What would make us switch to Track 2 (decision triggers)

We will reconsider at the **19–20 Nov checkpoint** if any of these happen:
- **S1:** the supplied repo cannot be containerised and tested reliably in under 5 minutes per full suite on our machine, even after test slicing.
- **S2:** the interface specification forbids the separate-verifier or artifact flow, *and* forbids shipping evidence files with tasks.
- **S3:** the organiser API gives no access to a code-capable model and we have no affordable alternative.

If none of these happen, **Track 1 is locked on 20 Nov.** If one does, the fallback is **T2-B EgressLens** with T2-A techniques (minimal pairs, blind baselines, evidence verification). It is documented in 03, so the pivot costs about one day of planning. Note that the FAQ allows only one track per team; switching is allowed only before submission.

## 6. Verdict

**Track 1: Coding Task Factory, with the Crucible concept.**

**Confidence:**
- About 60% that Track 1 is the better track for us. The two tracks are close on paper.
- About 25–35% chance of first place, conditional on executing the P0+P1 plan. With roughly 10–15 finalists from a nationwide field, no plan makes this likely, and winning is not guaranteed.

**The deciding factors are:**
1. Validity is the hardest and most heavily weighted part of the rubric (with implementation), and Track 1 leaves the most room for *measurable* rigour there.
2. A staged architecture limits the downside.
3. Our edge is structural, not cosmetic.
