#!/usr/bin/env python
"""Phase F1 spike: does a spec-format task built by crucible.specpack behave correctly under
Harbor 0.25.x with the organisers' exact validation commands?

The feature here is a deliberately trivial PLUMBING TOY (click._spike.double/triple). It is
not one of the 5 submission tasks and is never packaged as one.

Checks:
  census   click's own suite, 3 runs, in the task image, no network -> pass_to_pass
  nop      harbor run -p T -a nop    -k 1 -o OUT --no-delete -y   -> reward 0.0
  oracle   harbor run -p T -a oracle -k 1 -o OUT --no-delete -y   -> reward 1.0
  half     oracle on a variant whose patch implements 1 of 2 feature functions -> 0.5
  regress  oracle on a variant that implements both but breaks an existing test -> 0.0

usage: spike_harbor025.py --repo ../click --out build/phase-f/spike
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from crucible import specpack as S  # noqa: E402

HARBOR = Path(__file__).resolve().parents[1] / ".venv-harbor025/bin/harbor"
LABEL = ["--label", "crucible.phase=f1-spike"]


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def make_patch(repo: Path, changes: dict[str, str]) -> str:
    with tempfile.TemporaryDirectory() as td:
        w = Path(td) / "w"
        r = sh(["git", "clone", "-q", "--no-hardlinks", str(repo), str(w)])
        if r.returncode:
            raise RuntimeError(r.stderr)
        sh(["git", "-C", str(w), "checkout", "-q", "--detach", sh(["git", "-C", str(repo), "rev-parse", "HEAD"]).stdout.strip()])
        for rel, body in changes.items():
            (w / rel).parent.mkdir(parents=True, exist_ok=True)
            (w / rel).write_text(body)
        sh(["git", "-C", str(w), "add", "-N", "."])
        return sh(["git", "-C", str(w), "diff", "--no-color", "--no-ext-diff"]).stdout


def harbor_reward(task: Path, agent: str, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    cmd = [str(HARBOR), "run", "-p", str(task), "-a", agent, "-k", "1", "-o", str(out), "--no-delete", "-y"]
    t0 = time.time()
    r = sh(cmd, timeout=3600)
    (out / "harbor.stdout.log").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr)
    results = [p for p in out.rglob("result.json") if p.parent.parent.parent == out]
    rewards, errors = [], []
    for p in results:
        d = json.loads(p.read_text())
        vr = d.get("verifier_result") or {}
        rewards.append((vr.get("rewards") or {}).get("reward"))
        if d.get("exception_info"):
            errors.append(d["exception_info"].get("exception_type"))
    grading = [json.loads(p.read_text()) for p in out.rglob("verifier/grading.json")]
    return {"command": " ".join(cmd[1:]).replace(str(task), "<task>").replace(str(out), "<out>"),
            "exit": r.returncode, "seconds": round(time.time() - t0, 1), "trials": len(results),
            "rewards": rewards, "errors": errors,
            "grading": [{k: g[k] for k in ("reward", "fail_to_pass", "pass_to_pass")} for g in grading]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--repo-url", default="https://github.com/pallets/click.git")
    ap.add_argument("--base-ref", default="8.5.1")
    a = ap.parse_args()
    repo, out = a.repo.resolve(), a.out.resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    base = sh(["git", "-C", str(repo), "rev-parse", "HEAD"]).stdout.strip()
    tagged = sh(["git", "-C", str(repo), "rev-list", "-n1", a.base_ref]).stdout.strip()
    if base != tagged or sh(["git", "-C", str(repo), "status", "--porcelain"]).stdout.strip():
        print("repo must be a clean checkout of", a.base_ref, file=sys.stderr)
        return 2
    req = sh(["uv", "export", "--frozen", "--no-hashes", "--no-emit-project", "--only-group", "tests",
              "--no-header", "--no-annotate", "--directory", str(repo)]).stdout
    req = "".join(ln + "\n" for ln in req.splitlines() if ln.strip() and not ln.startswith(("-e", "#")))
    summary = {"schema": "crucible-spike-f1/1", "repo": "pallets/click", "base_ref": a.base_ref, "base_commit": base,
               "harbor": sh([str(HARBOR), "--version"]).stdout.strip(), "steps": {}}

    # 1. environment image + census (the repository's own pytest config, no network, 3 runs)
    proto = S.SpecTask(task_id="spike", repo="pallets/click", repo_url=a.repo_url, base_commit=base,
                       base_ref=a.base_ref, license="BSD-3-Clause", instruction="x", solution_patch="x",
                       feature_tests={}, fail_to_pass=["x"], pass_to_pass=["y"], requirements=req, pristine_root=repo)
    env_dir = out / "env-build"
    env_dir.mkdir()
    (env_dir / "Dockerfile").write_text(S.dockerfile(proto))
    (env_dir / "requirements.txt").write_text(req)
    tag = "crucible-spec-click:" + hashlib.sha256((S.dockerfile(proto) + req).encode()).hexdigest()[:12]
    t0 = time.time()
    b = sh(["docker", "build", "-q", *LABEL, "-t", tag, str(env_dir)])
    summary["steps"]["env_build"] = {"ok": b.returncode == 0, "image": tag, "seconds": round(time.time() - t0, 1),
                                     "log": b.stderr[-1500:] if b.returncode else ""}
    if b.returncode:
        (out / "summary.json").write_text(json.dumps(summary, indent=1))
        print(b.stderr[-3000:], file=sys.stderr)
        return 1
    census_runs = []
    for i in range(3):
        cdir = out / f"census{i}"
        cdir.mkdir()
        t0 = time.time()
        r = sh(["docker", "run", "--rm", "--network", "none", *LABEL, "-v", f"{S.TESTS_DIR}:/tests:ro",
                "-v", f"{cdir}:/out", tag, "python", "/tests/grade.py", "--census", "/out/c.json"], timeout=1800)
        (cdir / "stdout.log").write_text(r.stdout + r.stderr)
        census_runs.append(json.loads((cdir / "c.json").read_text())["outcomes"])
        census_runs[-1]["__seconds"] = round(time.time() - t0, 1)
    secs = [c.pop("__seconds") for c in census_runs]
    ids = set().union(*census_runs)
    stable = sorted(t for t in ids if all(c.get(t) == "passed" for c in census_runs))
    flaky = sorted(t for t in ids if len({c.get(t) for c in census_runs}) > 1)
    other = sorted(t for t in ids if t not in stable and t not in flaky)
    summary["steps"]["census"] = {"runs": 3, "seconds": secs, "stable_pass": len(stable), "flaky": flaky,
                                  "not_passing": {t: census_runs[0].get(t) for t in other}}
    print("census:", len(stable), "stable_pass,", len(flaky), "flaky,", len(other), "other", secs)

    # 2. spike task (toy feature) + variants
    double = "def double(x):\n    return 2 * x\n"
    triple = "def triple(x):\n    return 3 * x\n"
    unstyle_path = repo / "src/click/termui.py"
    feature_tests = {"tests/test_spike_feature.py": (
        "def test_double():\n    from click._spike import double\n\n    assert double(21) == 42\n\n\n"
        "def test_triple():\n    from click._spike import triple\n\n    assert triple(5) == 15\n")}
    f2p = ["tests/test_spike_feature.py::test_double", "tests/test_spike_feature.py::test_triple"]
    full = make_patch(repo, {"src/click/_spike.py": double + "\n\n" + triple})
    half = make_patch(repo, {"src/click/_spike.py": double})
    broken_src = unstyle_path.read_text().replace("return strip_ansi(text)", "return strip_ansi(text).upper()", 1)
    assert broken_src != unstyle_path.read_text(), "regression anchor not found"
    regress = make_patch(repo, {"src/click/_spike.py": double + "\n\n" + triple, "src/click/termui.py": broken_src})
    instruction = ("# Spike (plumbing only)\n\nAdd a module `click._spike` with functions `double(x)` and "
                   "`triple(x)` returning 2*x and 3*x. The repository is at /app.\n")
    variants = {"task": full, "variant-half": half, "variant-regress": regress}
    tasks = {}
    for name, patch in variants.items():
        t = S.SpecTask(task_id=f"click-spike-{name}", repo="pallets/click", repo_url=a.repo_url, base_commit=base,
                       base_ref=a.base_ref, license="BSD-3-Clause", instruction=instruction, solution_patch=patch,
                       feature_tests=feature_tests, fail_to_pass=f2p, pass_to_pass=stable, requirements=req,
                       pristine_root=repo, metadata={"purpose": "phase-f1 harbor 0.25 plumbing spike; not a task"})
        tasks[name] = S.build(t, out / "tasks" / name)

    # 3. Harbor 0.25, organisers' exact commands
    runs = {"nop": ("task", "nop", 0.0), "oracle": ("task", "oracle", 1.0),
            "half": ("variant-half", "oracle", 0.5), "regress": ("variant-regress", "oracle", 0.0)}
    for key, (tname, agent, expect) in runs.items():
        res = harbor_reward(tasks[tname], agent, out / "jobs" / key)
        res["expected"] = expect
        res["pass"] = res["trials"] == 1 and res["rewards"] == [expect] and not res["errors"]
        summary["steps"][key] = res
        print(key, "reward", res["rewards"], "expected", expect, "PASS" if res["pass"] else "FAIL", res["seconds"], "s")
        (out / "summary.json").write_text(json.dumps(summary, indent=1))
    summary["all_pass"] = all(summary["steps"][k]["pass"] for k in runs)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
