# Phase C evidence run

Commit `dabb99fb7e9b36c07611c959a9de89641f1a028d`, working tree **clean** (after: clean).
Source tree sha256 (git archive): `1cc9fe0142dde2d65023033f7e71f22f45a319152e0907fc05575669cf78e066`.

| Suite | Collected | Passed | Failed | Errors | Skipped | Residual demos | Exit | Seconds |
|---|---|---|---|---|---|---|---|---|
| Pure unit suite | 116 | 116 | 0 | 0 | 0 | 0 | 0 | 2.4 |
| Role-information-flow suite | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 0.7 |
| Holdout-integrity suite | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 18.0 |
| Reviewer-independence suite | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 0.5 |
| Repair-loop offline replay suite | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 10.9 |
| Security attack suite (Docker) | 38 | 38 | 0 | 0 | 0 | 2 | 0 | 72.6 |
| Docker verifier suite | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 53.0 |
| Fixture end-to-end CLI suite (Docker) | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 64.9 |
| Policy-approval suite (pre-flight 1) | 12 | 12 | 0 | 0 | 0 | 0 | 0 | 0.5 |
| Harbor fixture regression (Phase A H1-H8, real harbor) | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 97.1 |
| Phase C Harbor integration, 14 categories (real harbor) | 54 | 54 | 0 | 0 | 0 | 0 | 0 | 574.4 |

Total: {'collected': 328, 'passed': 328, 'failed': 0, 'errors': 0, 'skipped': 0}

`_RESIDUAL` tests pass when an attack still succeeds; they are not security passes.

## Harbor integration categories

| Category | Collected | Passed | Failed | Skipped |
|---|---|---|---|---|
| test_c01_task_packaging | 3 | 3 | 0 | 0 |
| test_c02_lint | 7 | 7 | 0 | 0 |
| test_c03_dependency_environment | 3 | 3 | 0 | 0 |
| test_c04_oracle | 2 | 2 | 0 | 0 |
| test_c05_nop | 2 | 2 | 0 | 0 |
| test_c06_patch_transfer | 3 | 3 | 0 | 0 |
| test_c07_separate_verifier | 2 | 2 | 0 | 0 |
| test_c08_reward_ingestion | 2 | 2 | 0 | 0 |
| test_c09_invalid_reward | 6 | 6 | 0 | 0 |
| test_c10_regrade | 2 | 2 | 0 | 0 |
| test_c11_network_policy | 8 | 8 | 0 | 0 |
| test_c12_dataset | 4 | 4 | 0 | 0 |
| test_c13_resources_timeouts | 6 | 6 | 0 | 0 |
| test_c14_certification_gates | 4 | 4 | 0 | 0 |

## Provenance

```json
{
 "agents_used": [
  "oracle",
  "nop"
 ],
 "anthropic_api_calls": 0,
 "docker_images_after": {
  "crucible-baseline:027b95705d6e": "cf0e2d9ead3e",
  "crucible-baseline:9749c742acad": "d79effdeab2a",
  "crucible-fixture-agent:test": "a98192e14519",
  "crucible-fixture-depquota-verifier:clean-dabb99fb7e9b": "5ff0ecae3747",
  "crucible-fixture-depquota-verifier:dev": "79d2522a24e6",
  "crucible-fixture-depquota-verifier:dev3": "6a330cbd5ba3",
  "crucible-fixture-depquota-verifier:pytest-dev": "6d8de24d76d7",
  "crucible-fixture-e2e-r1a:latest": "4e2079326731",
  "crucible-fixture-e2e:test": "73bd2d59d6c3",
  "crucible-fixture-repair-r1a:latest": "d4e4518dc8a4",
  "crucible-fixture-repair:rec": "768ba73a5eac",
  "crucible-fixture-repair:test": "6f5fccd9e1e6",
  "crucible-fixture-srclayout-noroots:test": "845719eff343",
  "crucible-fixture-srclayout-roots:test": "355223e27fac",
  "crucible-fixture-verifier:test": "8ba0d84b50ac"
 },
 "docker_images_before": {
  "crucible-baseline:027b95705d6e": "d5c22674f181",
  "crucible-baseline:9749c742acad": "d79effdeab2a",
  "crucible-fixture-agent:test": "3a636fc99ef1",
  "crucible-fixture-depquota-verifier:dev": "79d2522a24e6",
  "crucible-fixture-depquota-verifier:dev3": "6a330cbd5ba3",
  "crucible-fixture-depquota-verifier:pytest-dev": "6d8de24d76d7",
  "crucible-fixture-e2e-r1a:latest": "99ba1cf5ee2a",
  "crucible-fixture-e2e:test": "7c7998ba3bf2",
  "crucible-fixture-repair-r1a:latest": "e95389da37b1",
  "crucible-fixture-repair:rec": "768ba73a5eac",
  "crucible-fixture-repair:test": "d475ba915f53",
  "crucible-fixture-srclayout-noroots:test": "477184f920a1",
  "crucible-fixture-srclayout-roots:test": "5f80a43a726c",
  "crucible-fixture-verifier:test": "53c17f37523d"
 },
 "docker_server": "29.9.3",
 "finished": "2026-11-18T16:37:28+00:00",
 "git_commit": "dabb99fb7e9b36c07611c959a9de89641f1a028d",
 "git_tree": "8df213cd059e8d35863ea441301aa3129401f9be",
 "harbor": "0.26.0",
 "harbor_build_dir": "build/phase-c/clean-dabb99fb7e9b",
 "paid_model_calls": 0,
 "platform": "macOS-27.2.1-arm64-arm-64bit",
 "pytest": "8.3.3",
 "python": "3.12.12",
 "source_tree_sha256": "1cc9fe0142dde2d65023033f7e71f22f45a319152e0907fc05575669cf78e066",
 "started": "2026-11-18T16:22:33+00:00",
 "working_tree": "clean",
 "working_tree_after": "clean"
}
```
