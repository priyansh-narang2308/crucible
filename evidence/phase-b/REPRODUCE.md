# Reproducing Phase B evidence

Environment recorded at generation: see `summary.json` -> `environment`
(Python 3.12.12, Harbor 0.26.0, Docker server
29.9.3, commit `2a937cee322c245283ec042370a959ca7513e23a`).

No suite makes a live model call or spends API credit. The repair loop replays
`fixtures/minishop/repair/cassette.json` (hand-written SYNTHETIC answers).

```bash
uv sync
uv run python scripts/run_phase_b_suites.py          # 8 suites, raw logs + JUnit -> evidence/phase-b/suites
uv run python scripts/build_phase_b_evidence.py      # curated, redacted evidence
uv run python scripts/record_repair_cassette.py      # optional: re-record the scripted cassette (Docker)
```

Docker suites build images labelled `crucible.kind=fixture` / `crucible.fixture=1` and do not touch
other images or containers.
