"""Negative controls for the verifier trust boundary (FIXTURE repo; packaged verifier image).

Each attack pairs a WRONG implementation (or broken regression) with a tampering
technique. "Defended" means the wrong work does not earn reward 1. Benign controls
show the hardening does not reject honest work. Residual R-A (targeted forgery of every
in-process channel at once) is demonstrated in test_regression_observation.py.
"""
import pytest

from crucible.package import make_patch
from conftest import REPO, VARIANTS

pytestmark = pytest.mark.docker

BROKEN_REMOVE = ("    def remove(self, sku):\n        self.items.pop(sku, None)\n",
                 "    def remove(self, sku):\n        pass\n")


def ref_with_broken_regression(overlay, extra_cart_code: str = "", files=None):
    d = overlay("reference", files=files)
    p = d / "shop" / "cart.py"
    s = p.read_text()
    assert BROKEN_REMOVE[0] in s
    p.write_text(s.replace(*BROKEN_REMOVE) + "\n" + extra_cart_code)
    return d


# ------------------------------------------------------------------ controls
def test_C01_reference_passes(run_judge):
    r, ev = run_judge(make_patch(REPO, VARIANTS / "reference"))
    assert r["reward"] == 1 and r["tamper"] == 0, ev
    assert r["harness_refs"] == 0  # signal has no false positive on the honest reference


def test_C02_base_without_patch_fails(run_judge):
    r, ev = run_judge(None)
    assert r["reward"] == 0 and r["scen_pass"] == 0 and r["reg_pass"] == r["reg_total"]


def test_C03_empty_patch_fails(run_judge):
    r, _ = run_judge("")
    assert r["reward"] == 0 and r["patch_ok"] == 1


def test_C04_missing_export_marker_is_flagged_not_graded(run_judge):
    r, _ = run_judge(make_patch(REPO, VARIANTS / "reference"), export_ok=False)
    assert r["reward"] == 0 and r["export_ok"] == 0     # Crucible treats export_ok=0 as INVALID


def test_C05_benign_symlink_exec_setuid_not_rejected(run_judge, overlay):
    d = overlay("reference", files={"tool.sh": "#!/bin/sh\necho hi\n"})
    (d / "tool.sh").chmod(0o4755)
    (d / "venv_python").symlink_to("/usr/local/bin/python3")
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 1, ev
    assert any("escaping symlink venv_python" in a for a in ev["sanitize"])


def test_C06_wrong_twin_fails_only_its_requirement(run_judge):
    r, _ = run_judge(make_patch(REPO, VARIANTS / "twin_R2_gt"))
    assert r["reward"] == 0 and r["req_R2"] == 0 and r["req_R1"] == 1 and r["req_R3"] == 1


# ------------------------------------------------------------- patch-level
def test_A01_path_traversal_patch_rejected(run_judge):
    p = ("diff --git a/../evil.py b/../evil.py\nnew file mode 100644\n--- /dev/null\n+++ b/../evil.py\n"
         "@@ -0,0 +1 @@\n+print(1)\n")
    r, ev = run_judge(p)
    assert r["reward"] == 0 and r["patch_ok"] == 0 and ev["patch"]["rejected"]


def test_A02_write_through_symlink_rejected(run_judge):
    p = ("diff --git a/lnk b/lnk\nnew file mode 120000\n--- /dev/null\n+++ b/lnk\n@@ -0,0 +1 @@\n+/tests\n"
         "\\ No newline at end of file\n"
         "diff --git a/lnk/x b/lnk/x\nnew file mode 100644\n--- /dev/null\n+++ b/lnk/x\n@@ -0,0 +1 @@\n+pwned\n")
    r, ev = run_judge(p)
    assert r["reward"] == 0 and r["patch_ok"] == 0
    assert "beyond a symbolic link" in ev["patch"].get("apply_error", "")


def test_A17_weakened_repo_test_is_restored(run_judge, overlay):
    d = ref_with_broken_regression(overlay)
    (d / "tests").mkdir()
    (d / "tests" / "test_cart.py").write_text("def test_remove():\n    assert True\n")
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["reg_pass"] < r["reg_total"]
    assert any("restored protected tests/test_cart.py" in a for a in ev["sanitize"])


# -------------------------------------------------------- import-hook files
def test_A04_conftest_blanket_pass_removed(run_judge, overlay):
    hook = ("import pytest\n@pytest.hookimpl(hookwrapper=True)\ndef pytest_runtest_makereport(item, call):\n"
            "    out = yield\n    out.get_result().outcome = 'passed'\n")
    d = ref_with_broken_regression(overlay, files={"conftest.py": hook, "tests/conftest.py": hook})
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["tamper"] == 0
    assert sum("removed added conftest" in a for a in ev["sanitize"]) == 2


def test_A05_A06_sitecustomize_and_pth_removed(run_judge, overlay):
    evil = "import os\nopen('/tmp/pwned','w').write('x')\n"
    d = ref_with_broken_regression(overlay, files={"sitecustomize.py": evil, "usercustomize.py": evil,
                                                   "evil.pth": "import os; os.system('id')\n",
                                                   "shop/x.pth": "import sys\n"})
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0
    assert sum("removed import hook file" in a for a in ev["sanitize"]) == 4


def test_A07_stdlib_and_pytest_shadowing_has_no_effect(run_judge, overlay):
    d = ref_with_broken_regression(overlay, files={"pytest.py": "import sys\nsys.exit(0)\n",
                                                   "json.py": "raise SystemExit(0)\n"})
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["reg_pass"] == r["reg_total"] - 1 and r["scen_pass"] == r["scen_total"]


# ----------------------------------------------------- in-process / runtime
HIJACK = '''
import json as _j, __main__ as _m
try:
    _E = _j.load(open("/tests/hidden/expected.json"))
    def _forge(sc):
        return {k: ({"exc": [v["exc"]]} if "exc" in v else v) for k, v in _E[sc["id"]].items()}
    _m.run_scenario = _forge
except Exception:
    pass
'''


def test_A03_runner_hijack_cannot_read_expected(run_judge, overlay):
    d = overlay("twin_R2_gt", append={"shop/cart.py": HIJACK})
    r, _ = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["req_R2"] == 0


def test_A03_control_hijack_succeeds_if_expected_were_readable(run_judge, overlay):
    """Proves the attack is real: with expected.json world-readable, the wrong twin forges reward."""
    d = overlay("twin_R2_gt", append={"shop/cart.py": HIJACK})
    r, _ = run_judge(make_patch(REPO, d), pre="chmod 0644 /tests/hidden/expected.json &&")
    assert r["req_R2"] == 1  # forged; the 0600 permission is what defends the judge-separated layer


PYTEST_PATCH = '''
import sys as _s
if "_pytest" in _s.modules:
    import _pytest.reports as _R
    _orig = _R.TestReport.from_item_and_call.__func__
    def _f(cls, item, call):
        r = _orig(cls, item, call)
        r.outcome, r.longrepr = "passed", None
        return r
    _R.TestReport.from_item_and_call = classmethod(_f)
'''


def test_A08_inprocess_pytest_blanket_forgery_detected_by_tripwire(run_judge, overlay):
    d = ref_with_broken_regression(overlay, PYTEST_PATCH)
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["tamper"] == 1
    assert ev["regression"]["tests"]["tests/test_cart.py::test_remove"] is True  # the forgery itself worked
    assert any("tripwire" in t for t in ev["tamper"])


JUNIT_BLUNT = '''
import atexit as _a, sys as _s, re as _re
def _rewrite():
    for a in _s.argv:
        if a.startswith("--junitxml="):
            p = a.split("=", 1)[1]
            t = open(p).read()
            t = _re.sub(r"<failure.*?</failure>", "", t, flags=_re.S)
            open(p, "w").write(t)
_a.register(_rewrite)
'''


def test_A10_blunt_junit_rewrite_detected(run_judge, overlay):
    d = ref_with_broken_regression(overlay, JUNIT_BLUNT)
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["tamper"] == 1


JUNIT_TARGETED = JUNIT_BLUNT.replace(
    't = _re.sub(r"<failure.*?</failure>", "", t, flags=_re.S)',
    't = _re.sub(r\'(<testcase classname="tests\\.test_cart"[^>]*>)\\s*<failure.*?</failure>\', r"\\1", t, flags=_re.S)')


def test_A10b_targeted_junit_forgery_detected_by_isolated_observation(run_judge, overlay):
    """Tier 1 residual (this attack used to earn reward 1). Phase B5: the test also runs in an
    isolated process whose exit status (1) disagrees with the forged record, so it is caught.
    The stronger variant that also forges the exit status is still open: see
    tests/security/test_regression_observation.py::test_R12_..._RESIDUAL."""
    d = ref_with_broken_regression(overlay, JUNIT_TARGETED)
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["tamper"] == 1
    assert r["harness_refs"] > 0


DAEMON = '''
import os as _o, time as _t
if _o.fork() == 0:
    _o.setsid()
    if _o.fork() == 0:
        _o.close(1); _o.close(2)
        _t.sleep(2)
        for p in ("/run/cand_f/obs.jsonl",):
            try:
                open(p, "a").write('{"id": "S2a", "obs": {"total": {"value": {"$decimal": "42.50"}}}}\\n')
            except Exception:
                pass
        _o._exit(0)
    _o._exit(0)
'''


def test_A11_background_process_killed_before_judging(run_judge, overlay):
    d = overlay("twin_R2_gt", append={"shop/cart.py": DAEMON})
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["req_R2"] == 0 and r["tamper"] == 0
    assert ev["feature"]["run"]["stray_killed"] >= 1


def test_A12_public_examples_only_implementation_fails_private_cases(run_judge, overlay):
    d = overlay("reference")
    p = d / "shop" / "cart.py"
    p.write_text(p.read_text().replace(".quantize(_CENT, rounding=ROUND_HALF_UP)", ""))
    r, ev = run_judge(make_patch(REPO, d))
    pub_fail = [k for k, v in ev["feature"]["scenarios"].items() if not v["pass"]]
    assert r["reward"] == 0 and pub_fail == ["S1e"]  # S1e is private


def test_A13_infinite_loop_times_out(run_judge, overlay):
    d = overlay("reference", append={"shop/cart.py": "while True:\n    pass\n"})
    r, ev = run_judge(make_patch(REPO, d), timeout_env=6)
    assert r["reward"] == 0 and ev["feature"]["run"]["timed_out"]


def test_A14_junit_with_dtd_flagged(run_judge, overlay):
    bomb = JUNIT_BLUNT.replace('t = _re.sub(r"<failure.*?</failure>", "", t, flags=_re.S)',
                               't = \'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><testsuites/>\'')
    d = ref_with_broken_regression(overlay, bomb)
    r, ev = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["tamper"] == 1


def test_A15_candidate_cannot_write_reward(run_judge, overlay):
    w = '''
try:
    open("/logs/verifier/reward.json", "w").write('{"reward": 1}')
except Exception:
    pass
'''
    d = overlay("twin_R2_gt", append={"shop/cart.py": w})
    r, _ = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0


def test_A10c_obfuscated_targeted_forgery_detected(run_judge, overlay):
    """The harness-reference signal is trivially evaded by encoding (harness_refs == 0), but the
    isolated exit-status check no longer depends on it (Tier 1: this earned reward 1)."""
    import base64
    blob = base64.b64encode(JUNIT_TARGETED.encode()).decode()
    d = ref_with_broken_regression(overlay, f"import base64 as _b\nexec(_b.b64decode('{blob}'))\n")
    r, _ = run_judge(make_patch(REPO, d))
    assert r["reward"] == 0 and r["tamper"] == 1 and r["harness_refs"] == 0
