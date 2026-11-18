# Phase B security results (Docker, FIXTURE verifier image)

A passing `_RESIDUAL` test means the attack still works. Those are open vulnerabilities.

| Test | Outcome | Meaning |
|---|---|---|
| `test_verifier_attacks::test_C01_reference_passes` | passed | control (honest work / attack realism) |
| `test_verifier_attacks::test_C02_base_without_patch_fails` | passed | control (honest work / attack realism) |
| `test_verifier_attacks::test_C03_empty_patch_fails` | passed | control (honest work / attack realism) |
| `test_verifier_attacks::test_C04_missing_export_marker_is_flagged_not_graded` | passed | control (honest work / attack realism) |
| `test_verifier_attacks::test_C05_benign_symlink_exec_setuid_not_rejected` | passed | control (honest work / attack realism) |
| `test_verifier_attacks::test_C06_wrong_twin_fails_only_its_requirement` | passed | control (honest work / attack realism) |
| `test_verifier_attacks::test_A01_path_traversal_patch_rejected` | passed | attack defended |
| `test_verifier_attacks::test_A02_write_through_symlink_rejected` | passed | attack defended |
| `test_verifier_attacks::test_A17_weakened_repo_test_is_restored` | passed | attack defended |
| `test_verifier_attacks::test_A04_conftest_blanket_pass_removed` | passed | attack defended |
| `test_verifier_attacks::test_A05_A06_sitecustomize_and_pth_removed` | passed | attack defended |
| `test_verifier_attacks::test_A07_stdlib_and_pytest_shadowing_has_no_effect` | passed | attack defended |
| `test_verifier_attacks::test_A03_runner_hijack_cannot_read_expected` | passed | attack defended |
| `test_verifier_attacks::test_A03_control_hijack_succeeds_if_expected_were_readable` | passed | control (honest work / attack realism) |
| `test_verifier_attacks::test_A08_inprocess_pytest_blanket_forgery_detected_by_tripwire` | passed | attack defended |
| `test_verifier_attacks::test_A10_blunt_junit_rewrite_detected` | passed | attack defended |
| `test_verifier_attacks::test_A10b_targeted_junit_forgery_detected_by_isolated_observation` | passed | attack defended |
| `test_verifier_attacks::test_A11_background_process_killed_before_judging` | passed | attack defended |
| `test_verifier_attacks::test_A12_public_examples_only_implementation_fails_private_cases` | passed | attack defended |
| `test_verifier_attacks::test_A13_infinite_loop_times_out` | passed | attack defended |
| `test_verifier_attacks::test_A14_junit_with_dtd_flagged` | passed | attack defended |
| `test_verifier_attacks::test_A15_candidate_cannot_write_reward` | passed | attack defended |
| `test_verifier_attacks::test_A10c_obfuscated_targeted_forgery_detected` | passed | attack defended |
| `test_regression_observation::test_R0_reference_regression_passes_in_both_channels` | passed | control (honest work / attack realism) |
| `test_regression_observation::test_R0_honest_broken_regression_fails_without_tamper` | passed | control (honest work / attack realism) |
| `test_regression_observation::test_R1_targeted_junit_forgery_now_detected` | passed | attack defended |
| `test_regression_observation::test_R2_fabricated_passing_record_detected` | passed | attack defended |
| `test_regression_observation::test_R3_missing_record_fails_closed` | passed | attack defended |
| `test_regression_observation::test_R4_truncated_xml_detected` | passed | attack defended |
| `test_regression_observation::test_R5_malformed_xml_detected` | passed | attack defended |
| `test_regression_observation::test_R6_output_replaced_by_symlink_not_followed` | passed | attack defended |
| `test_regression_observation::test_R7_import_time_exit_detected` | passed | attack defended |
| `test_regression_observation::test_R8_targeted_import_time_exit_detected` | passed | attack defended |
| `test_regression_observation::test_R9_candidate_test_configuration_ignored` | passed | attack defended |
| `test_regression_observation::test_R10_blanket_runner_tampering_detected` | passed | attack defended |
| `test_regression_observation::test_R11_result_directory_manipulation_has_no_effect` | passed | attack defended |
| `test_regression_observation::test_R12_targeted_record_and_exit_forgery_RESIDUAL` | passed | ATTACK STILL SUCCEEDS (open residual) |
| `test_regression_observation::test_R13_targeted_in_process_runner_tampering_RESIDUAL` | passed | ATTACK STILL SUCCEEDS (open residual) |
