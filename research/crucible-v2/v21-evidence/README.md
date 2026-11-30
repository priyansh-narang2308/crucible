# CRUCIBLE V2.1 evidence (2026-11-18). FIXTURE ONLY.

Everything here was produced on `crucible/fixtures/minishop`, a synthetic fixture repo.
No number in this folder may be reported as a result on the supplied hackathon repository.

- `security/`: one JSON per verifier attack/control run (reward + full judge detail). Source: `crucible/tests/security/test_verifier_attacks.py`.
- `certify/`: the generation-time certificate, holdout ledger (seal -> freeze -> score) and sealed holdout manifest. Source: `crucible/tests/security/test_certify_fixture.py`.
- `harbor/`: real Harbor 0.26.0 trials (oracle / nop / wrong twin / transfer edge cases / regrade). Source: `crucible/tests/harbor/test_harbor_fixture.py`.
- `TEST_INVENTORY.txt`: the 82 tests that passed in the final run (`uv run pytest tests`, 194 s, 18 Nov 2026).

Cost: $0. No model or API calls were made.
