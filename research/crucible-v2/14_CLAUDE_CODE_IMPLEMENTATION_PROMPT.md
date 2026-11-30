# 14 — Claude Code Implementation Prompt (Tier 1)

Paste the block below into a fresh Claude Code session at the root of a **new** project folder (not `research/`). It implements Tier 1 only. Tier 2 and 3 get separate prompts once Tier 1 exits.

---

```text
You are implementing CRUCIBLE Tier 1: a pipeline that generates new feature-development tasks
on a supplied Python repository and ships each as a Harbor 0.26.0 task package with executable
evidence that its tests reject wrong implementations of each stated requirement.

READ FIRST (do not skip; they are the spec):
- research/crucible-v2/05_CERTIFICATION_ENGINE_V2.md   (stages S0–S3, P; schemas; statuses)
- research/crucible-v2/07_FINAL_SYSTEM_ARCHITECTURE.md  (modules, package layout, hardened test.sh)
- research/crucible-v2/02_COMPLETE_HARBOR_CAPABILITY_MATRIX.md §8 (task.toml + export_patch.sh)
- research/crucible-v2/03_HARBOR_EXECUTION_SPIKES.md    (what Harbor actually does at 0.26.0)
- research/crucible-v2/spike-evidence/spike-task-xfer/  (working templates: task.toml, tests/test.sh, Dockerfiles)
- research/crucible-v2/10_MVP_AND_SCOPE_CONTROL.md       (Tier 1 scope and cut list — obey it)

HARD RULES
1. Never commit secrets. Read ANTHROPIC_API_KEY from env only. Add .env to .gitignore and a gitleaks pre-commit hook.
2. Refuse any paid LLM call unless CRUCIBLE_BUDGET_USD is set; record every call in ledger.jsonl
   (role, model, input sha256s, tokens, cost). Enforce per-stage caps.
3. Every LLM response is cached by request hash; `--replay` must run fully offline from the cache.
4. Always run harbor with HARBOR_TELEMETRY=off. Pin harbor==0.26.0.
5. Never use a working-tree directory artifact. Transfer = [[verifier.collect]] export_patch.sh → /crucible_out.
6. Verifier: environment_mode="separate", dedicated tests/Dockerfile, network_mode="no-network",
   all deps baked in, pytest run as `nobody` via setpriv, reward decided by root parsing JUnit
   against expected_ids.json — never the pytest exit code.
7. Information-flow policy (05 §B) is enforced in code by crucible.flow and covered by unit tests:
   test author never receives the reference patch; repairer never receives holdout/.
8. Never call a surviving mutant "equivalent"; use "unresolved". Always store full denominators.
9. No aggregate score anywhere. Per-requirement statuses: CERTIFIED / WEAK(reason) / REJECTED; stages may be INCONCLUSIVE.
10. Do not touch Docker containers, images or volumes not labelled `crucible.*`. Do not run `docker system prune`.
11. Log every manual correction to MANUAL_INTERVENTIONS.md.
12. Do not implement Tier 2/3 items (experiment, agent benchmark, audit mode, second language, dashboard).

BUILD ORDER (commit after each step; each step ends with tests passing)
1. Skeleton: uv project, Python 3.12, package `crucible`, Typer CLI, ruff, pytest, Makefile
   (test, lint, reproduce-offline). crucible.toml loader (07 §6).
2. crucible.harbor: package writer from templates (task.toml, environment/Dockerfile,
   tests/Dockerfile, test.sh, run_hidden.py, export_patch.sh, solve.sh); runner wrapper for
   `harbor lint/run/job regrade`; result.json parser honouring reward_valid and exception types;
   manifest check (any failed/skipped artifact ⇒ INVALID).
   Acceptance: integration test packages a tiny FIXTURE repo (label it fixture/) and gets
   oracle=1, nop=0, lint clean.
3. crucible.repo + crucible.lang.python: language detect, test command, baseline ×3 with flaky
   quarantine, coverage map, protected paths, JUnit runner, stub variants.
4. crucible.sandbox: warm container from the verifier image + repo; apply/run/reset via docker exec;
   per-run timeout; label containers crucible.*.
5. crucible.contract: JSON-Schema for contract.yaml (05 §A), deterministic validator rules 1–5,
   instruction renderer (examples verbatim + "graded as a diff against the starting commit"),
   example harness that executes an example against an implementation dir.
6. crucible.ledger, crucible.llm (Anthropic Python SDK, structured JSON outputs, Batch path for
   probe/reviewer/near-miss roles, record/replay), crucible.flow.
7. crucible.gen: seed → contract author → validator → alt-reading probe → reviewer → reference
   → tests (tagged @pytest.mark.req("Rk")) → discovery near-misses → sealed holdout (hashes in ledger).
8. crucible.certify: S1 (Harbor oracle ×2, nop, F2P-on-base, P2P-on-ref), S2 (validity checks 1–4,
   attribution classes, statuses, ≤2 repair rounds), freeze (tests sha256), S3 (holdout denominators,
   regression provenance, 3 Harbor replay checks per task via regrade with replaced agent.patch;
   fallback oracle --ae SOLUTION_PATCH).
9. crucible.profile + crucible.report: certificate.json (05 §G) → REPORT.md; dataset SUMMARY.md + funnel.
10. Negative controls NC1–NC9 (08 §2) as `crucible calibrate`, run on real generated tasks.

DEFINITION OF DONE (Tier 1)
- `crucible ingest && crucible generate --n-seeds 12 && crucible certify && crucible package`
  on the supplied repo yields ≥ 8 SHIP tasks, each lint-clean, oracle=1 ×2, nop=0, with
  certificate.json + REPORT.md.
- `make reproduce-offline` rebuilds all certificates from cache with no API key.
- calibration/REPORT.md lists every control and whether it was caught.
- COSTS.md totals the ledger.

When something in Harbor behaves differently from the docs, trust executed behaviour, add a
regression test that pins it, and note it in docs/HARBOR_NOTES.md.
Ask before any action that spends money beyond the configured budget or deletes non-crucible data.
```

---

**Notes for the team:**
- Start this prompt on **19 Nov, after the supplied repo is known**. If it is not Python, edit rule 3/step 3 for the right adapter first.
- Do the Day-3 spikes (non-root agent user, replay on the real images) before step 8.
