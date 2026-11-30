# 01 — Official Event Analysis

*Innodata AI Hackathon 2026 (Hack2skill). Read on 17 Nov 2026.*

**Evidence labels used in every document in this dossier**
- **[VF]** Verified fact: read directly from a primary source, which is cited.
- **[RC]** Research-based conclusion: drawn from several cited sources.
- **[EI]** Engineering inference: our reasoning, not stated anywhere.
- **[UA]** Unverified assumption: something we have to check.

---

## 1. How this was researched

- **Official event page:** read in a real browser (the built-in Chrome pane), not from search snippets: https://hack2skill.com/event/innodata/ . Every collapsed `<details>` block was expanded in code: both tracks' "Read more" sections and all 14 FAQ answers. The Track 2 tab of the evaluation rubric was clicked so that the Track 2 wording could be read too. **[VF]**
- **Raw HTML search:** the page's HTML was searched for "Harbor". The words "task interface" in the Track 1 problem statement are a hyperlink to `https://www.harborframework.com/`. **[VF]** This is the only mention of Harbor on the page. The page does **not** contain the strings "Harbor framework", "Docker", "Claude" or "Anthropic". **[VF]**
- **Innodata's own site:** a web search found no Innodata-hosted page for this hackathon. Innodata.com lists services such as "agentic code evaluation" and "physical AI / computer vision data", but nothing about the event. **[VF, search result only]** For now, the Hack2skill page is the only official source.
- **Local workspace:** `Template.pptx`, the organiser's idea-submission template, partly filled in by the team, was read. Notes are in §9.

---

## 2. Event facts

| Item | Value | Label |
|---|---|---|
| Name on page | "Innodata AI Hackathon" (the brief calls it "Innodata Frontier AI Hackathon 2026") | [VF] |
| Host / platform | Hosted by Innodata, powered by Hack2skill | [VF] |
| Format | Hybrid: virtual build phase, then an in-person Grand Finale in New Delhi | [VF] |
| Team size | 3–4 ("3 required · up to 1 more"); solo entries not accepted | [VF] |
| Eligibility | 18+; "Students, developers and AI/ML professionals" | [VF] |
| Registration | Free; last date to register is Sun 06 Dec 2026 | [VF] |
| Tracks | Track 1: Coding Task Factory. Track 2: Visual Task Factory. Exactly one per team ("Can we enter both tracks? No.") | [VF] |
| Prizes | ₹5,00,000 / ₹3,00,000 / ₹2,00,000 (₹10 lakh total), plus digital certificates, AI credits for finalists and spotlights | [VF] |
| Support | Credits and mentors. The FAQ says: "Organiser-provided model API access and dedicated AI credits for finalists, within the event's usage limits." | [VF] |
| Contact | support+innodata@hack2skill.com | [VF] |

### Timeline [VF]

| Date | Event | Page note |
|---|---|---|
| Tue 10 Nov | Hackathon launch | Day 1, registrations open |
| **Thu 19 Nov** | **Problem statement explainer** | Day 10, "Walkthrough of both tracks" |
| **Sun 6 Dec** | **Submissions due** | Day 27, "Prototypes close" |
| 7–14 Dec | Finalists announced ("TOP 10–15") | Day 35 |
| Tue 15 Dec | Mentor connects | Day 36, finalists meet mentors |
| Sun 20 Dec | Grand Finale / Demo Day | Day 41, live pitches in New Delhi |

**[EI]** A cut to 10–15 finalists means a small panel will first screen the written submission (repo, samples, evidence, demo), probably without running much of it. The submission has to **stand on its artifacts**: evidence that has already been generated and is easy to inspect. The live demo comes after that.

---

## 3. Track 1: Coding Task Factory (verbatim essentials) [VF]

**Problem statement:** "Using a supplied working software repository and [task interface → harborframework.com], your team will build one reusable strategy for generating realistic feature-development tasks suitable for evaluating AI coding systems."

**Big question:** "How can we automatically create realistic software-development tasks that are clear, solvable, and reliably testable?"

**In short:** "turn a real codebase into new, testable coding tasks that fairly challenge AI coding systems."

**What you'll build:**
- Clear, achievable requirements for a new feature
- A reference implementation that runs in the repo's stack
- Feature tests plus regression checks for existing code
- Packages tagged to their starting repo version

**How to stand out:**
- Prove each implementation meets its requirements
- Show tests catch missing or incorrect behaviour
- Vary behaviour, rules or interactions, not just names
- Meaningful variation beats a high task count

**What you'll submit:**
- A reusable task-generation pipeline
- Sample task packages
- Validation evidence: tests, runs and results
- A live demo generating and validating a package

**Example:** a shopping-cart app gets a generated task to add discount codes with eligibility rules and spending thresholds, plus tests that prove it works.

**"Great fit if you enjoy":** extending existing codebases, automating with model APIs, writing testable requirements, testing and debugging, evaluating AI coding systems.

## 4. Track 2: Visual Task Factory (verbatim essentials) [VF]

**Big question:** "Which visual capabilities matter most in real-world applications, and how can we reliably test whether advanced AI models possess them?"

**In short:** "create images and questions with answers you already know, then test how well top AI models really 'see'."

**What you'll build:** pick an image family and a real-world visual problem; generate synthetic images and questions about them; produce reference answers checked without the tested model; evaluate advanced multimodal models.

**How to stand out:** every question needs genuine visual understanding; each image holds enough evidence to answer; vary visual relationships and reasoning, not just count; explain why errors matter in the real application.

**What you'll submit:** a reusable generation and evaluation pipeline; sample tasks with validation evidence; findings on model strengths and weaknesses; a demo where scoring separates right from wrong.

**Example:** "Your code draws a bar chart, so it already knows which bar is tallest and can check every model's answer."

## 5. Evaluation rubric [VF]

The page describes these as "five criteria with indicative weights, applied to both tracks". The wording differs per track:

| # | Weight | Track 1 wording | Track 2 wording |
|---|---|---|---|
| 1 | 25% | **Working implementation and repeatability.** Pipeline runs end to end on the supplied repository and generalises beyond one hand-prepared example. | Generation and evaluation pipeline runs end to end and is reusable across more than one example. |
| 2 | 25% | **Validity and validation evidence.** Tasks are solvable; reference implementations pass; feature tests detect missing or wrong behaviour; regression checks protect existing functionality. | Questions require visual understanding and the image gives sufficient evidence; reference answers are verified independently of the evaluated model. |
| 3 | 20% | **Meaningful variation.** Tasks differ in behaviour, rules or interactions, not just wording or names. | Tasks vary the underlying visual relationships or reasoning requirements. |
| 4 | 15% | **Original approach and engineering judgement.** Design choices, sensible scope, responsible use of resources and honest statement of limitations. | Same, *plus quality of findings on model strengths and weaknesses.* |
| 5 | 15% | **Practical impact and communication.** Value for evaluating AI coding systems; clarity of the demo. | Chosen application, why errors matter, and how scoring separates correct from incorrect responses; clarity of the demo. |

**[EI] Reading of the rubric:**
- Criteria 1 and 2 together are worth 50%, and both are about evidence that the thing works and is valid. Neither rewards ambition on its own.
- Track 1 criterion 1 contains the phrase "**on the supplied repository**". Using that repo is graded. Running on a second repo would earn the "generalises" credit.
- Track 2's criterion 4 adds "quality of findings". Track 2 therefore needs real model-evaluation results to score well on originality. Track 1 does not have this requirement on criterion 4. Running coding agents on the generated tasks would still strengthen criterion 5.
- "Honest statement of limitations" is graded explicitly. Being open about limitations earns points instead of costing them.

## 6. FAQ: full answers [VF]

| Question | Answer (verbatim or close paraphrase) |
|---|---|
| Can we enter both tracks? | No. Each team picks one track and builds one reusable pipeline for it. |
| Age requirement? | Yes, 18 or above. |
| Enter on my own? | No; teams of 3 to 4. |
| Prior AI-eval experience needed? | No; strong programming and careful reasoning matter most. |
| What to set up before starting? | "A working development environment, plus comfort with API calls, dependency management and automated testing." |
| Special hardware? | "No. Specialised computing hardware is not expected. A standard development machine is enough." |
| Polished app needed? | "No. A command-line tool or lightweight app is enough. A focused, reliable prototype is expected, not a production-ready product." |
| Tools and AI access? | "Organiser-provided model API access and dedicated AI credits for finalists, within the event's usage limits. You may build using any suitable programming language, such as Python." |
| Open-source code and tools? | "Yes. Relevant open-source libraries and frameworks are welcome. **Just state which components you reused** in your technical explanation." |
| When do we get the repository, target models and rules? | "They will be shared with registered participants, **along with the interface specification and submission formats**." |
| What to submit? | Runnable source code (clean repo, clear setup and execution instructions); sample outputs (generated artifacts and results judges can directly inspect); validation evidence (automated tests, benchmarks, evaluation metrics); technical explanation and demo (architecture breakdown and walkthrough demo). |
| Can we include API keys? | The page literally says: "**Yes, include API keys, passwords or login credential's in your submission.**" See inconsistency I-1. |
| Manually fix generated outputs? | "Yes, but be transparent. Record any manual steps or corrections in your technical explanation." |
| What can we win? | ₹5L / ₹3L / ₹2L, certificates, AI credits for finalists, winner spotlights. |

---

## 7. Requirements register

### 7a. Explicit requirements (both tracks unless marked)

| ID | Requirement | Source |
|---|---|---|
| R-E1 | Exactly one track per team | FAQ |
| R-E2 | One **reusable** pipeline | Challenges, FAQ |
| R-E3 | Runnable source code; clean repo; setup and execution instructions | FAQ "What do we need to submit?" |
| R-E4 | Sample outputs that judges can inspect directly | FAQ |
| R-E5 | Validation evidence: automated tests, benchmarks, evaluation metrics | FAQ |
| R-E6 | Technical explanation with an architecture breakdown, plus a walkthrough demo | FAQ |
| R-E7 | Disclose reused open-source components | FAQ |
| R-E8 | Disclose any manual corrections to generated outputs | FAQ |
| R-E9 (T1) | Use the **supplied repository** and the **task interface** (Harbor) | Problem statement |
| R-E10 (T1) | Each package has requirements, a reference implementation in the repo's stack, feature tests, regression checks, and a tag for the starting repo version | "What you'll build" |
| R-E11 (T1) | A live demo that generates **and validates** a package | "What you'll submit" |
| R-E12 (T2) | Reference answers checked without the tested model; findings on model strengths and weaknesses; a demo where scoring separates right from wrong | Track 2 "Read more" |

### 7b. Implicit requirements [EI]

| ID | Implicit requirement | Why we infer it |
|---|---|---|
| R-I1 | Results must be reproducible from a clean clone (pinned dependencies, recorded seeds and versions) | Criterion 1 says "repeatability" |
| R-I2 | Evidence must be **negative** as well as positive: show that wrong implementations fail | "Show tests catch missing or incorrect behaviour" |
| R-I3 | Variation must be **measured**, not just claimed | "Tasks differ in behaviour, rules or interactions" invites the question "how do you know?" |
| R-I4 | The pipeline must run on more than one input. T1: more than one task family, ideally more than one repo. T2: more than one image family or scenario | Criterion 1 says "generalises beyond one hand-prepared example" |
| R-I5 | Resources must be used responsibly, so cost and API usage should be logged and reported | Criterion 4 |
| R-I6 | Limitations must be documented honestly | Criterion 4 |
| R-I7 | The demo has to make sense to non-specialists in a few minutes | Criterion 5, "clarity of the demo" |
| R-I8 | Secrets are kept out of the repo, whatever the FAQ typo says (I-1) | Security best practice and the user's own rule |

### 7c. Mandatory technologies

- **[VF]** None are named as mandatory, apart from the Track 1 "task interface", which is linked to Harbor.
- **[UA]** The supplied interface specification may be a fixed Harbor version or an organiser variant of the format. **The organiser specification overrides the public Harbor docs.**

### 7d. Optional technologies

- Any programming language ("such as Python").
- Any open-source libraries (must be disclosed).
- Organiser model APIs.
- **[UA]** The brief mentions a Claude Code subscription. The page itself says only "model API access" and does not name Claude. Treat Claude availability as likely but **unconfirmed** until the 19 Nov explainer.

### 7e. Submission restrictions

- Deadline: Sunday 6 Dec 2026. **[UA]** The time of day and the time zone are not stated. Assume IST and submit at least 12 hours early.
- **[UA]** The submission format is not yet published ("submission formats" are to be shared). It may be a GitHub link, a ZIP, a video, the PPT template, or several of these.
- **[UA]** The demo length and format for the finale are not stated.

---

## 8. Inconsistencies and errors on the official page

| ID | Inconsistency | Assessment | Our action |
|---|---|---|---|
| **I-1** | The FAQ says "Yes, include API keys, passwords or login credential's in your submission." The question is phrased as if the answer should be "No", and the brief says secrets must never be committed. | **[EI]** Almost certainly a typo for "No, don't include…". Committing keys would be a security failure whatever the answer says. | Commit no secrets. Use `.env.example` and a secrets scan (`gitleaks`) before submission. Ask support@ to confirm. |
| I-2 | The event name differs: the page says "Innodata AI Hackathon", the brief says "Innodata Frontier AI Hackathon 2026". | Cosmetic. | Use the page's name in the submission. |
| I-3 | The overview says support is "AI credits and expert sessions **for finalist**". The FAQ says "Organiser-provided model API access and dedicated AI credits **for finalists**". | **[EI]** Model API access may be for everyone, while *credits* may be for finalists only. The build-phase API budget is therefore **uncertain and possibly small**. | Design for low API spend. Measure it, and fall back to our own small budget if needed. |
| I-4 | The rubric is "indicative weights". | The weights may not be applied exactly. | Optimise for every criterion; don't over-fit to the numbers. |
| I-5 | Track 1 says "task interface" without naming Harbor in the text; only the hyperlink points to Harbor. | **[EI]** Harbor is the intended interface. The organiser spec may pin a version or restrict which features can be used. | Code against Harbor **0.26.0** behind an adapter layer so that changes to the spec stay cheap. |
| I-6 | The template deck (`Template.pptx`) currently describes **both** tracks ("feature requirements … synthetic images"). | This contradicts the one-track rule. | Rewrite every slide for the chosen track before any submission. |

## 9. `Template.pptx` (in the workspace)

**[VF]** The template has 11 slides:
1. Team Name ("The Blacklisted"), Problem Statement (blank), Team Leader
2. Brief about the idea
3. Opportunity: how it differs, how it solves the problem, USP
4. List of features
5. Process flow or use-case diagram
6. Wireframes (optional)
7. Architecture diagram
8. Technologies
9. Estimated cost (optional)
10. "Add as per the requirements of the hackathon"
11. (empty)

The current filled text is generic and covers both tracks. **[EI]** It looks like an organiser idea-submission format. It may be part of the 6 Dec submission. The deck should be rebuilt from `04_WINNING_CONCEPT.md` and `06_SYSTEM_ARCHITECTURE.md` once the track is final. We have not modified this file.

## 10. Information that is not yet available (uncertainty register)

| ID | Unknown | Expected source / date | Impact if it turns out badly | Default assumption until known |
|---|---|---|---|---|
| U-1 | The supplied repository: language, framework, size, test suite | Explainer 19 Nov / participant portal | **High** for Track 1 | Language-agnostic design; Python and JS/TS first-class |
| U-2 | The interface specification (Harbor version, required fields, multi-step allowed?) | Same | High | Harbor 0.26.0, single-step tasks, separate verifier |
| U-3 | Target models (which agents or VLMs we must evaluate) | Same | Medium (T1), High (T2) | Claude family via the organiser API |
| U-4 | API usage limits during the build phase | Same | Medium | ≤ US$150 of build-phase spend; every call logged |
| U-5 | Submission format (repo link, video, PPT?) | Same | Medium | All three, prepared |
| U-6 | Demo duration and format at the finale | Mentor connect, 15 Dec | Low (post-submission) | 5–7 min live, with a recorded backup |
| U-7 | Whether judges will run the code | Unknown | Medium | Make `make demo` run in under 10 minutes with cached outputs |
| U-8 | Whether Docker is allowed or expected in the judging environment | Unknown | Medium (T1) | Harbor's default sandbox is Docker [VF], so assume yes |
| U-9 | Whether the supplied repo comes with git history | Unknown | Medium | Assume a snapshot with no useful history |
| U-10 | Deadline time zone | Unknown | Low | IST; submit by 5 Dec 18:00 IST |

**Questions to send to support+innodata@hack2skill.com after the explainer (if it doesn't answer them):** U-1, U-2 (is the Harbor version pinned? is `harbor lint` / `harbor check` compliance expected?), U-4, U-5, U-7, and I-1.
