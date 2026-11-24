"""Verifier grading (runs inside the task container, standard library plus pytest only).

    python /tests/grade.py              grade: writes /logs/verifier/reward.txt and grading.json
    python /tests/grade.py --census F   record outcomes of the repository's own test suite to F

Reward: 0.0 if any pass_to_pass test did not pass; otherwise passed fail_to_pass / all
fail_to_pass. If pytest could not run (no outcome file, or pytest's internal/usage error),
no reward is written and the script exits non-zero, so Harbor records an error (null).
"""
import json
import os
import subprocess
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
LOGS = "/logs/verifier"


def run_pytest(outcomes_path, junit_path=None):
    env = dict(os.environ)
    env.update({"CRUCIBLE_OUTCOMES": outcomes_path, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": TESTS + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")})
    cmd = [sys.executable, "-m", "pytest", "-p", "crucible_outcomes", "-p", "no:cacheprovider",
           "--continue-on-collection-errors", "-q", "-rN", "--rootdir=/app"]
    if junit_path:
        cmd.append("--junitxml=" + junit_path)
    r = subprocess.run(cmd, cwd="/app", env=env, capture_output=True, text=True)
    return r


def compute(f2p, p2p, out):
    """The reward formula. A test counts only if its final outcome is exactly "passed"."""
    f2p_passed = [t for t in f2p if out.get(t) == "passed"]
    p2p_broken = [t for t in p2p if out.get(t) != "passed"]
    reward = 0.0 if p2p_broken else (len(f2p_passed) / len(f2p) if f2p else 0.0)
    return {
        "reward": reward,
        "fail_to_pass": {"total": len(f2p), "passed": len(f2p_passed),
                         "failed": [{"id": t, "outcome": out.get(t, "missing")} for t in f2p if t not in f2p_passed]},
        "pass_to_pass": {"total": len(p2p), "broken": len(p2p_broken),
                         "broken_ids": [{"id": t, "outcome": out.get(t, "missing")} for t in p2p_broken[:50]]},
    }


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def main(argv):
    if len(argv) == 3 and argv[1] == "--census":
        r = run_pytest(argv[2])
        sys.stdout.write(r.stdout[-3000:])
        return 0 if load(argv[2]) is not None else 4

    os.makedirs(LOGS, exist_ok=True)
    f2p = load(os.path.join(TESTS, "fail_to_pass.json"))
    p2p = load(os.path.join(TESTS, "pass_to_pass.json"))
    outcomes_path = os.path.join(LOGS, "outcomes.json")
    r = run_pytest(outcomes_path, os.path.join(LOGS, "junit.xml"))
    with open(os.path.join(LOGS, "pytest.log"), "w") as f:
        f.write(r.stdout + "\n--- stderr ---\n" + r.stderr)
    res = load(outcomes_path)
    if res is None or res.get("exitstatus") in (2, 3, 4) and not res.get("outcomes"):
        sys.stderr.write("grader: pytest did not run (exit %s); no reward written\n" % r.returncode)
        return 3
    report = compute(f2p, p2p, res["outcomes"])
    report["pytest_exitstatus"] = res.get("exitstatus")
    reward = report["reward"]
    with open(os.path.join(LOGS, "grading.json"), "w") as f:
        json.dump(report, f, indent=1)
    with open(os.path.join(LOGS, "reward.txt"), "w") as f:
        f.write(repr(round(reward, 6)) + "\n")
    print(json.dumps({k: report[k] if k == "reward" else {"total": report[k]["total"]} for k in
                      ("reward", "fail_to_pass", "pass_to_pass")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
