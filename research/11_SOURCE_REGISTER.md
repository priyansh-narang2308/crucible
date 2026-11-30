# 11 — Source Register

Access date for all entries: **17 Nov 2026**. "Read" means the primary content was opened and read. "Summary" means the claim comes from a search-engine summary of the source, and the full text was not read. Claims marked "Summary" should be verified against the paper before we quote them in the final submission.

| # | Source | URL | Claim supported | Access | Reliability | Open uncertainty |
|---|---|---|---|---|---|---|
| 1 | Hack2skill official event page | https://hack2skill.com/event/innodata/ | Tracks, rubric (both tracks), FAQs, timeline, prizes; "task interface" hyperlinks to harborframework.com | Read (rendered DOM, all `<details>` expanded) | Primary, authoritative | FAQ typo on API keys (I-1); submission format not yet published |
| 2 | Template.pptx (local workspace) | `./Template.pptx` | Idea-submission template structure | Read (XML text extracted) | Primary (organiser template, team-filled) | Whether it is part of the 6 Dec submission |
| 3 | Harbor homepage | https://www.harborframework.com/ | "framework for specifying sandboxed agent tasks"; from the makers of Terminal-Bench | Read | Primary | — |
| 4 | Harbor docs index | https://docs.harborframework.com/llms.txt | Docs structure | Read | Primary | — |
| 5 | Harbor docs: task overview, configuration, verifier, lint, run-a-job | https://docs.harborframework.com/tasks/overview.md (and siblings) | Task layout, `task.toml` fields, reward files, lint rules, CLI | Read | Primary | No "last updated" date shown |
| 6 | Harbor GitHub repo @ `11980e05e7809fd4b19610d81b9b2c170829edbc` | https://github.com/harbor-framework/harbor | Source of oracle/nop agents, claude-code OAuth support, quality-checker rubric, CHANGELOG, bundled docs (solution, instruction, separate-verifier, multi-step, create-a-task) | Read (shallow clone, not executed) | Primary | — |
| 7 | Harbor releases | https://github.com/harbor-framework/harbor/releases | v0.26.0 latest (13 Nov) | Read | Primary | Year inferred as 2026 |
| 8 | Harbor `pyproject.toml` | https://raw.githubusercontent.com/harbor-framework/harbor/main/pyproject.toml | Python ≥ 3.12, Apache-2.0, entry point | Read | Primary | — |
| 9 | Harbor news: "Cracking down on reward hacking" (28 Oct 2026) | docs-mintlify/news/reward-hacking.mdx (in repo) | `harbor check` 11-point rubric; `harbor analyze`; separate verifiers by default; reward-file reset; artifact sanitisation; lint "does not guarantee correctness" | Read | Primary | — |
| 10 | Harbor adapters: featurebench, featbench, swesmith READMEs | `adapters/*/README.md` (in repo) | How feature and bug benchmarks map to Harbor; F2P/P2P; ablation method | Read | Primary | — |
| 11 | FeatureBench (ICLR 2026) | https://arxiv.org/abs/2602.10975 | 200+30 tasks, 24 repos, avg 790 LoC / 15.7 files; best model (Claude Opus 4.5) 11.0% | Summary | High (peer-reviewed) | Exact numbers to re-verify from the paper |
| 12 | FeatBench | https://arxiv.org/abs/2509.22237 | NL-only feature tasks; F2P/P2P; evolving pipeline | Read (adapter README) | Medium-high | — |
| 13 | SWE-smith (NeurIPS 2025 D&B) | https://arxiv.org/abs/2504.21798 | 50k instances / 128 repos by breaking tests | Summary | High | — |
| 14 | R2E-Gym (NeurIPS 2025) | https://arxiv.org/abs/2504.07164 | SWE-GEN procedural environments; hybrid verifiers; 8,135 tasks | Summary | High | — |
| 15 | UTBoost (ACL 2025) | https://arxiv.org/abs/2506.09289 | 26/500 SWE-bench Verified with insufficient tests; 92/584 passing patches wrong; ranking changes | Summary | High | Later version reports different totals |
| 16 | SWE-bench Verified (OpenAI) | https://openai.com/index/introducing-swe-bench-verified/ | 93 developers screened tasks | Summary (via UTBoost search) | High | Not opened directly |
| 17 | Terminal-Bench paper | https://arxiv.org/abs/2601.11868 | 89 tasks, multi-reviewer manual verification, adversarial cheating attempts | Summary | High | "3 h per task" is from a secondary source (LessWrong) |
| 18 | "Benchmarks as Software" (TB 2.1) | arXiv 2611.08417 | ~30% of tasks had issues after audit | Summary (aggregator) | **Low until verified** | Do not quote without reading |
| 19 | MutGen | https://arxiv.org/abs/2506.02954 | 100% coverage vs 4% mutation score example; mutation-guided LLM tests | Summary | Medium-high | — |
| 20 | LLM mutant generation (FSE 2025) | https://arxiv.org/abs/2406.09843 | LLM mutants: higher fault detection, more equivalent/uncompilable | Summary | High | — |
| 21 | N-Version Programming with Coding Agents | https://arxiv.org/abs/2606.20158 | Divergence signals spec ambiguity; correlated faults | Summary | Medium (preprint) | Search tool flagged metadata oddities; verify |
| 22 | BlindTest "VLMs are blind" | https://arxiv.org/abs/2407.06581 | VLMs fail simple geometric perception | Summary | High | — |
| 23 | BLINK | https://arxiv.org/abs/2404.12390 | 14 CV tasks, 3,807 MCQs; "see but not perceive" | Summary (similar-papers page) | Medium | — |
| 24 | MMStar | https://arxiv.org/abs/2403.20330 | Many items answerable without image; GeminiPro 42.9% on MMMU without image | Summary | High | — |
| 25 | CharXiv (NeurIPS 2024) | https://arxiv.org/abs/2406.18521 | GPT-4o 47.1% vs human 80.5% on reasoning; robustness drops up to 34.5% | Summary | High | — |
| 26 | SPHINX | https://arxiv.org/abs/2511.20814 | Synthetic verifiable visual puzzle gym; GPT-5 ~51% | Summary | Medium | Versions disagree on numbers |
| 27 | TACIT | https://arxiv.org/abs/2603.00206 | Programmatic visual benchmark with near-miss distractors | Summary | Medium | — |
| 28 | MechVQA | https://arxiv.org/abs/2605.30794 | Mechanical drawing understanding is brittle | Summary | Medium | — |
| 29 | AECV-Bench | https://arxiv.org/abs/2601.04819 | Floor plans: OCR strong, symbol counting weak | Summary | Medium | Door/window detail from a secondary source |
| 30 | DrawingVQA | https://arxiv.org/abs/2607.15418 | Construction drawings QA | Summary | Medium | Results not seen |
| 31 | Circuit-MLLM / AMSbench / ElectroVizQA | https://arxiv.org/abs/2609.15668 · https://arxiv.org/abs/2505.24138 · https://arxiv.org/abs/2412.00102 | Circuit VQA prior art exists (reduces T2-A originality) | Summary | Medium | — |
| 32 | Innodata website (services) | https://innodata.com/ | Advertises agentic code evaluation and physical-AI/CV data services; no hackathon page found | Summary (search) | Medium | No official Innodata event page located |
| 33 | Anthropic model list and pricing (claude-api reference, cached 2026-11-03) | Anthropic docs (via the bundled claude-api skill) | Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50 per MTok; Batch −50% | Read | Primary | Organiser access terms may differ |
| 34 | Local machine inspection | `sw_vers`, `sysctl`, `df`, `docker`, `uv`, `python3` | M4 / 16 GB / 43 GB free; Docker installed, daemon off; Python 3.13.9; uv 0.8.19 | Executed | Primary | — |

## Claims we explicitly did **not** verify
- The Hack2skill page does not mention a "Claude Code subscription". It appears only in the team brief.
- Whether the supplied repo has git history, and what language it uses.
- Exact usage limits and target models.
- Any statement about competitor submissions. All competitor-density reasoning is **[EI]**.
