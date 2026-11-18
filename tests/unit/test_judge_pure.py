from crucible.verifier import judge as J


def test_patch_path_checks():
    ok = "diff --git a/shop/x.py b/shop/x.py\n--- a/shop/x.py\n+++ b/shop/x.py\n"
    assert J.check_patch_paths(ok) == []
    assert J.check_patch_paths("diff --git a/../evil b/../evil\n")
    assert J.check_patch_paths("rename to ../../etc/x\n")
    assert J.check_patch_paths("+++ b/.git/hooks/pre-commit\n")
    assert J.check_patch_paths('diff --git "a/\\303\\251" "b/\\303\\251"\n')
    assert J.check_patch_paths("--- /dev/null\n+++ b/new.py\n") == []
    assert J.check_patch_paths("+++ /abs/path\n")


def test_values_equal_decimal_numeric():
    assert J.values_equal({"$decimal": "9.00"}, {"$decimal": "9.000"})
    assert not J.values_equal({"$decimal": "9.00"}, {"$decimal": "9.01"})
    assert not J.values_equal({"$decimal": "9.00"}, 9)
    assert not J.values_equal(1, True)          # bool is not int here
    assert J.values_equal([1, "a"], [1, "a"])


def test_scenario_passes_exception_by_mro():
    exp = {"apply": {"exc": "shop.errors.InvalidCode"}}
    assert J.scenario_passes(exp, {"apply": {"exc": ["shop.errors.InvalidCode", "builtins.Exception"]}})[0]
    assert not J.scenario_passes(exp, {"apply": {"value": None}})[0]
    assert not J.scenario_passes(exp, {})[0]


def test_nodeid_key():
    assert J.nodeid_key("tests/test_cart.py::test_remove") == ("tests.test_cart", "test_remove")
    assert J.nodeid_key("tests/test_c.py::TestK::test_m[1]") == ("tests.test_c.TestK", "test_m[1]")


# ---------------------------------------------------------------- P0 verifier hardening
IDS = ["tests/test_cart.py::test_remove", "tests/test_cart.py::test_add"]
RUN = {"rc": 1, "timed_out": False}


def _junit(cases, tests_attr=None, extra=""):
    body = "".join(f'<testcase classname="{c}" name="{n}">{"<failure/>" if f else ""}</testcase>' for c, n, f in cases)
    n = len(cases) if tests_attr is None else tests_attr
    return f'<?xml version="1.0"?><testsuites><testsuite name="pytest" tests="{n}">{body}</testsuite>{extra}</testsuites>'.encode()


def _ok_cases(fail_remove=False):
    return [("tests.test_cart", "test_remove", fail_remove), ("tests.test_cart", "test_add", False),
            ("test_tw_aa", "test_tw_pass_aa", False), ("test_tw_aa", "test_tw_fail_bb", True)]


def test_junit_clean_report():
    r = J.parse_junit(_junit(_ok_cases()), IDS, "aa", "bb", RUN)
    assert r["tamper"] == [] and "error" not in r and all(r["tests"].values())


def test_junit_missing_testcase_fails_and_is_listed():
    cases = [c for c in _ok_cases() if c[1] != "test_add"]
    r = J.parse_junit(_junit(cases), IDS, "aa", "bb", RUN)
    assert r["tests"]["tests/test_cart.py::test_add"] is False and r["missing"] == ["tests/test_cart.py::test_add"]


def test_junit_truncated_or_absent_never_passes():
    raw = _junit(_ok_cases())
    for bad in (raw[: len(raw) // 2], None, b"", b"<html/>"):
        r = J.parse_junit(bad, IDS, "aa", "bb", RUN)
        assert not any(r["tests"].values()) and (r["tamper"] or r.get("error"))


def test_junit_count_mismatch_and_nameless_case_are_tamper():
    assert J.parse_junit(_junit(_ok_cases(), tests_attr=9), IDS, "aa", "bb", RUN)["tamper"]
    nameless = _junit(_ok_cases()).replace(b'name="test_add"', b'name=""')
    assert J.parse_junit(nameless, IDS, "aa", "bb", RUN)["tamper"]


def test_junit_bad_exit_code_or_timeout_is_error():
    assert "exit code 2" in J.parse_junit(_junit(_ok_cases()), IDS, "aa", "bb", {"rc": 2, "timed_out": False})["error"]
    assert "timed out" in J.parse_junit(_junit(_ok_cases()), IDS, "aa", "bb", {"rc": None, "timed_out": True})["error"]


def test_junit_forged_tripwire_detected():
    cases = [(c, n, False) for c, n, _ in _ok_cases()]   # blanket pass, including the must-fail tripwire
    assert any("tripwire" in t for t in J.parse_junit(_junit(cases), IDS, "aa", "bb", RUN)["tamper"])


def test_main_fails_closed(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(J, "kill_uid", lambda uid: 0)
    rc = J.main(["--tests", str(tmp_path / "missing"), "--out", str(tmp_path / "o"), "--no-patch",
                 "--work", str(tmp_path / "w")])
    assert rc == 2
    rew = json.loads((tmp_path / "o" / "reward.json").read_text())
    assert rew["reward"] == 0 and rew["judge_error"] == 1
