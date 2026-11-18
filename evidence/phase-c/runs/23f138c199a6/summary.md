# Phase C evidence run

Commit `23f138c199a6f4beb1cef0991951ef4530b569b9`, working tree **clean** (after: clean).
Source tree sha256 (git archive): `804161719ddb82e31cf44d7cdf067c326f98935e0f22bf7993a2d478b55f3ee1`.

| Suite | Collected | Passed | Failed | Errors | Skipped | Residual demos | Exit | Seconds |
|---|---|---|---|---|---|---|---|---|
| Phase C Harbor integration, 14 categories (real harbor) | 54 | 54 | 0 | 0 | 0 | 0 | 0 | 584.7 |

Total: {'collected': 54, 'passed': 54, 'failed': 0, 'errors': 0, 'skipped': 0}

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
  "crucible-baseline:027b95705d6e": "754a5e28667f",
  "crucible-baseline:9749c742acad": "8c8656cd28eb",
  "crucible-baseline:a24cac83cdd4": "952b2536a327",
  "crucible-baseline:c8e8ca355c39": "98a8c516a8df",
  "crucible-fixture-agent:test": "a0b49903305c",
  "crucible-fixture-depquota-verifier:clean-23f138c199a6": "a37c7d776140",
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
 "docker_server": "29.9.3",
 "finished": "2026-11-18T19:41:51+00:00",
 "git_commit": "23f138c199a6f4beb1cef0991951ef4530b569b9",
 "git_tree": "9c5e5c7d51d61193fa0018f546802eabaadbbc57",
 "harbor": "0.26.0",
 "harbor_build_dir": "build/phase-c/clean-23f138c199a6",
 "paid_model_calls": 0,
 "platform": "macOS-27.2.1-arm64-arm-64bit",
 "pytest": "8.3.3",
 "python": "3.12.12",
 "source_tree_sha256": "804161719ddb82e31cf44d7cdf067c326f98935e0f22bf7993a2d478b55f3ee1",
 "started": "2026-11-18T19:32:06+00:00",
 "working_tree": "clean",
 "working_tree_after": "clean"
}
```
