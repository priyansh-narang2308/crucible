# Phase C evidence run

Commit `f0b206f52418df0396433e5016223a1fd646c387`, working tree **clean** (after: clean).
Source tree sha256 (git archive): `51f05a716b44b7906a0b41934401b8b5c3087e21d8690ea11216e9feb9974c2c`.

| Suite | Collected | Passed | Failed | Errors | Skipped | Residual demos | Exit | Seconds |
|---|---|---|---|---|---|---|---|---|
| Pure unit suite | 119 | 119 | 0 | 0 | 0 | 0 | 0 | 2.4 |
| Role-information-flow suite | 18 | 18 | 0 | 0 | 0 | 0 | 0 | 0.6 |
| Holdout-integrity suite | 27 | 27 | 0 | 0 | 0 | 0 | 0 | 17.7 |
| Reviewer-independence suite | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 0.5 |
| Repair-loop offline replay suite | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 10.8 |
| Security attack suite (Docker) | 39 | 39 | 0 | 0 | 0 | 1 | 0 | 100.2 |
| Docker verifier suite | 14 | 14 | 0 | 0 | 0 | 0 | 0 | 68.2 |
| Fixture end-to-end CLI suite (Docker) | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 91.8 |
| Policy-approval suite (pre-flight 1) | 12 | 12 | 0 | 0 | 0 | 0 | 0 | 0.5 |
| Harbor fixture regression (Phase A H1-H8, real harbor) | 9 | 9 | 0 | 0 | 0 | 0 | 0 | 166.2 |
| Phase C Harbor integration, 14 categories (real harbor) | 54 | 50 | 4 | 0 | 0 | 0 | 1 | 938.3 |
| Phase D intel, discovery, contracts, twins | 19 | 19 | 0 | 0 | 0 | 0 | 0 | 0.7 |
| Phase E intake and generalisation | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0.6 |

Total: {'collected': 367, 'passed': 363, 'failed': 4, 'errors': 0, 'skipped': 0}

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
| test_c11_network_policy | 8 | 4 | 4 | 0 |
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
  "crucible-baseline:027b95705d6e": "754a5e28667f",
  "crucible-baseline:9749c742acad": "8c8656cd28eb",
  "crucible-baseline:a24cac83cdd4": "952b2536a327",
  "crucible-baseline:c8e8ca355c39": "98a8c516a8df",
  "crucible-fixture-agent:test": "a0b49903305c",
  "crucible-fixture-depquota-verifier:clean-dabb99fb7e9b": "5ff0ecae3747",
  "crucible-fixture-depquota-verifier:clean-f0b206f52418": "e8c44f0321c6",
  "crucible-fixture-depquota-verifier:dev": "79d2522a24e6",
  "crucible-fixture-depquota-verifier:dev3": "6a330cbd5ba3",
  "crucible-fixture-depquota-verifier:pytest-dev": "6d8de24d76d7",
  "crucible-fixture-e2e-r1a:latest": "aa56ce5866ba",
  "crucible-fixture-e2e:test": "4d67def49930",
  "crucible-fixture-lendlib-f2-verifier:f2-r1": "6a771f962545",
  "crucible-fixture-lendlib-f3-verifier:f3-r1": "7fc5e9923e8f",
  "crucible-fixture-repair-r1a:latest": "36531a1ac833",
  "crucible-fixture-repair:rec": "768ba73a5eac",
  "crucible-fixture-repair:test": "ad59d78b8d4c",
  "crucible-fixture-srclayout-noroots:test": "0dc0b2ddbc7e",
  "crucible-fixture-srclayout-roots:test": "bed6e6c8b046",
  "crucible-fixture-verifier:test": "df7d8702f8e5"
 },
 "docker_images_before": {
  "crucible-baseline:027b95705d6e": "7725aad66e87",
  "crucible-baseline:9749c742acad": "8c8656cd28eb",
  "crucible-baseline:a24cac83cdd4": "952b2536a327",
  "crucible-baseline:c8e8ca355c39": "98a8c516a8df",
  "crucible-fixture-agent:test": "2dd1b6569ab3",
  "crucible-fixture-depquota-verifier:clean-dabb99fb7e9b": "5ff0ecae3747",
  "crucible-fixture-depquota-verifier:dev": "79d2522a24e6",
  "crucible-fixture-depquota-verifier:dev3": "6a330cbd5ba3",
  "crucible-fixture-depquota-verifier:pytest-dev": "6d8de24d76d7",
  "crucible-fixture-e2e-r1a:latest": "94b41b519ef5",
  "crucible-fixture-e2e:test": "ce3e98672934",
  "crucible-fixture-lendlib-f2-verifier:f2-r1": "6a771f962545",
  "crucible-fixture-lendlib-f3-verifier:f3-r1": "7fc5e9923e8f",
  "crucible-fixture-repair-r1a:latest": "df67b99152bb",
  "crucible-fixture-repair:rec": "768ba73a5eac",
  "crucible-fixture-repair:test": "0217bb0dcc9c",
  "crucible-fixture-srclayout-noroots:test": "93483ad119ff",
  "crucible-fixture-srclayout-roots:test": "459310e0d682",
  "crucible-fixture-verifier:test": "645843465d79"
 },
 "docker_server": "29.9.3",
 "finished": "2026-11-18T19:12:20+00:00",
 "git_commit": "f0b206f52418df0396433e5016223a1fd646c387",
 "git_tree": "7bfcfbe3ff92671a44ab3436e9ce570f45a143f1",
 "harbor": "0.26.0",
 "harbor_build_dir": "build/phase-c/clean-f0b206f52418",
 "paid_model_calls": 0,
 "platform": "macOS-27.2.1-arm64-arm-64bit",
 "pytest": "8.3.3",
 "python": "3.12.12",
 "source_tree_sha256": "51f05a716b44b7906a0b41934401b8b5c3087e21d8690ea11216e9feb9974c2c",
 "started": "2026-11-18T18:49:01+00:00",
 "working_tree": "clean",
 "working_tree_after": "clean"
}
```
