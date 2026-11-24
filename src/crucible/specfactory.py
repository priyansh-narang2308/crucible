"""Spec-format task factory (Track 1): one approved feature -> one validated task package.

Inputs (factory/<repo>/<feature>/): contract.yaml, instruction.md, reference/ (the files the
reference changes, full copies), tests/<feature test file>, twins.json (hand-written wrong
implementations, one target requirement each).

Steps (all local Docker, no network inside containers, no model calls):
  1. validate: approval recorded, contract shape, every test named test_r<N>_..., >= min tests
     per requirement, test names unique
  2. patches: reference and twins as `git diff` against the base commit
  3. image + census: the task image; the repository's own suite 3x -> stable pass list
  4. split: run the feature tests at base and with the reference.
       fail at base, pass with reference -> fail_to_pass
       pass at both                       -> guard (added to pass_to_pass)
       fail with the reference            -> ERROR (the reference or the test is wrong)
  5. package: crucible.specpack
  6. verify locally: base reward 0.0, reference reward 1.0
  7. mutation testing:
       twins   hand-written, targeted -> attribution.classify (attributed/collateral/...)
       mutants generated automatically from every line the reference adds (operator swaps,
               statement deletion) -> killed / survived, with the requirement(s) that killed
  8. Harbor 0.25 nop and oracle with the organisers' exact command
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import yaml

from crucible import attribution as A
from crucible import specpack as S

LABEL = ["--label", "crucible.phase=f-factory"]
TEST_NAME = re.compile(r"^test_r(\d+)_\w+$")


class FactoryError(RuntimeError):
    pass


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


# ---------------------------------------------------------------- 1. validation
def feature_tests(path: Path) -> list[str]:
    tree = ast.parse(path.read_text())
    return [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]


def validate(contract: dict, test_file: Path) -> dict[str, str]:
    """Return {test name: requirement}. Raises FactoryError on any problem."""
    reqs = contract["requirements"]
    names = feature_tests(test_file)
    errs, mapping = [], {}
    if len(names) != len(set(names)):
        errs.append("duplicate test names")
    if "parametrize" in test_file.read_text():
        errs.append("pytest.mark.parametrize is not allowed: test ids must be plain function names")
    for n in names:
        m = TEST_NAME.match(n)
        if not m:
            errs.append(f"{n}: name must be test_r<N>_...")
            continue
        r = f"R{m.group(1)}"
        if r not in reqs:
            errs.append(f"{n}: requirement {r} not in contract")
        mapping[n] = r
    for r in reqs:
        k = sum(1 for v in mapping.values() if v == r)
        if k < contract.get("min_tests_per_requirement", 2):
            errs.append(f"{r}: only {k} tests")
    if errs:
        raise FactoryError("; ".join(errs))
    return mapping


# ---------------------------------------------------------------- 2. patches
def make_patch(repo: Path, base: str, changes: dict[str, str]) -> str:
    with tempfile.TemporaryDirectory() as td:
        w = Path(td) / "w"
        r = sh(["git", "clone", "-q", "--no-checkout", str(repo), str(w)])
        if r.returncode:
            raise FactoryError(r.stderr)
        sh(["git", "-C", str(w), "checkout", "-q", "--detach", base])
        for rel, body in changes.items():
            (w / rel).parent.mkdir(parents=True, exist_ok=True)
            (w / rel).write_text(body)
        sh(["git", "-C", str(w), "add", "-N", "."])
        return sh(["git", "-C", str(w), "diff", "--no-color", "--no-ext-diff"]).stdout


def overlay_changes(overlay: Path) -> dict[str, str]:
    return {p.relative_to(overlay).as_posix(): p.read_text() for p in sorted(overlay.rglob("*")) if p.is_file()}


# ---------------------------------------------------------------- 7b. automatic mutants
MUTATIONS = [  # (name, regex on one line, replacement)
    ("eq_to_ne", r" == ", " != "), ("ne_to_eq", r" != ", " == "),
    ("is_not_to_is", r" is not ", " is "), ("is_to_is_not", r" is (?!not )", " is not "),
    ("and_to_or", r" and ", " or "), ("or_to_and", r" or ", " and "),
    ("drop_not", r"\bnot (?=[\w(])", ""), ("in_to_not_in", r" in (?=[\w(])", " not in "),
    ("true_to_false", r"\bTrue\b", "False"), ("false_to_true", r"\bFalse\b", "True"),
    ("none_to_empty", r"(?<=[=(] )None\b", '""'),
    ("startswith_to_endswith", r"\.startswith\(", ".endswith("),
    ("removesuffix_drop", r"\.removesuffix\([^)]*\)", ""),
]
STATEMENT = re.compile(r"^(\s+)(continue|break|return\b.*|raise\b.*|\w[\w.\[\]]*\s*(=|\+=|-=)\s*.+|[\w.]+\(.*\))$")


def added_lines(patch: str) -> dict[str, list[int]]:
    """{file: [1-based line numbers in the new file that the patch adds]} (src files only)."""
    out, cur, line = {}, None, 0
    for ln in patch.splitlines():
        if ln.startswith("+++ b/"):
            cur = ln[6:]
            out.setdefault(cur, [])
        elif ln.startswith("@@"):
            line = int(re.search(r"\+(\d+)", ln).group(1)) - 1
        elif cur and not ln.startswith("---"):
            if ln.startswith("+"):
                line += 1
                out[cur].append(line)
            elif ln.startswith(" "):
                line += 1
    return {f: v for f, v in out.items() if f.startswith("src/") and f.endswith(".py")}


def string_lines(source: str) -> set[int]:
    """Line numbers covered by string literals (docstrings, multi-line strings): never mutated."""
    out = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.end_lineno > node.lineno:
            out.update(range(node.lineno, node.end_lineno + 1))
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            out.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    return out


def generate_mutants(overlay: Path, patch: str) -> list[dict]:
    mutants, seen = [], set()
    for rel, lines in added_lines(patch).items():
        full = (overlay / rel).read_text()
        src, skip = full.split("\n"), string_lines(full)
        for no in lines:
            if no in skip:
                continue
            text = src[no - 1]
            stripped = text.strip()
            if not stripped or stripped.startswith(("#", '"', "'", ":", ".. ")) or stripped.startswith(("def ", "class ")):
                continue
            cands = [(name, re.sub(rx, rep, text, count=1)) for name, rx, rep in MUTATIONS if re.search(rx, text)]
            m = STATEMENT.match(text)
            if m and not stripped.startswith(("else", "elif", "try", "except", "with ")):
                cands.append(("delete_statement", m.group(1) + "pass"))
            for name, new in cands:
                if new == text:
                    continue
                body = src.copy()
                body[no - 1] = new
                joined = "\n".join(body)
                try:  # compile, not just parse: catches e.g. a nonlocal left without a binding
                    compile(joined, rel, "exec")
                except SyntaxError:
                    continue
                h = hashlib.sha256(joined.encode()).hexdigest()
                if h in seen:
                    continue
                seen.add(h)
                mutants.append({"mutant_id": f"mu_{len(mutants) + 1:03d}_{name}", "file": rel, "line": no,
                                "operator": name, "old": stripped, "new": new.strip(), "content": joined})
    return mutants


# ---------------------------------------------------------------- docker runner
@dataclass
class Env:
    image: str
    tests_dir: Path          # a packaged task's tests/ (grade.py, json lists, pristine tar, feature/)

    def run(self, patch: str | None, workdir: Path, timeout: int = 900) -> dict:
        """Apply `patch` (or nothing) in a fresh container, run the verifier, return grading +
        outcomes. No network."""
        workdir.mkdir(parents=True, exist_ok=True)
        logs = workdir / "logs"
        if logs.exists():
            shutil.rmtree(logs)
        logs.mkdir()
        (workdir / "candidate.patch").write_text(patch or "")
        script = ("cd /app && if [ -s /cand/candidate.patch ]; then git apply /cand/candidate.patch || exit 97; fi; "
                  "bash /tests/test.sh")
        t0 = time.time()
        try:
            r = sh(["docker", "run", "--rm", "--network", "none", *LABEL, "-v", f"{self.tests_dir}:/tests:ro",
                    "-v", f"{workdir}:/cand:ro", "-v", f"{logs}:/logs/verifier", self.image, "bash", "-c", script],
                   timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"status": "timeout"}
        res = {"status": "ok", "exit": r.returncode, "seconds": round(time.time() - t0, 1)}
        if r.returncode == 97:
            res["status"] = "patch_failed"
            return res
        g, o = logs / "grading.json", logs / "outcomes.json"
        if not g.exists() or not o.exists():
            res["status"] = "no_result"
            res["log"] = (r.stdout + r.stderr)[-2000:]
            return res
        res["grading"] = json.loads(g.read_text())
        res["outcomes"] = json.loads(o.read_text())["outcomes"]
        return res


def build_image(task: S.SpecTask, ctx_dir: Path) -> str:
    df = S.dockerfile(task)
    tag = "crucible-spec-click:" + hashlib.sha256((df + task.requirements).encode()).hexdigest()[:12]
    if sh(["docker", "image", "inspect", tag]).returncode == 0:
        return tag
    ctx_dir.mkdir(parents=True, exist_ok=True)
    (ctx_dir / "Dockerfile").write_text(df)
    (ctx_dir / "requirements.txt").write_text(task.requirements)
    b = sh(["docker", "build", "-q", *LABEL, "-t", tag, str(ctx_dir)])
    if b.returncode:
        raise FactoryError("image build failed: " + b.stderr[-2000:])
    return tag


def census(image: str, out: Path, runs: int = 3) -> dict:
    cache = out / "census.json"
    if cache.exists() and json.loads(cache.read_text()).get("image") == image:
        return json.loads(cache.read_text())
    results = []
    for i in range(runs):
        d = out / f"census{i}"
        d.mkdir(parents=True, exist_ok=True)
        r = sh(["docker", "run", "--rm", "--network", "none", *LABEL, "-v", f"{S.TESTS_DIR}:/tests:ro",
                "-v", f"{d}:/out", image, "python", "/tests/grade.py", "--census", "/out/c.json"], timeout=1800)
        if r.returncode:
            raise FactoryError("census failed: " + (r.stdout + r.stderr)[-2000:])
        results.append(json.loads((d / "c.json").read_text())["outcomes"])
    ids = set().union(*results)
    stable = sorted(t for t in ids if all(c.get(t) == "passed" for c in results))
    flaky = sorted(t for t in ids if len({c.get(t) for c in results}) > 1)
    failing = sorted(t for t in ids if t not in stable and t not in flaky
                     and any(c.get(t) not in ("passed", "skipped") for c in results))
    doc = {"image": image, "runs": runs, "stable_pass": stable, "flaky": flaky, "failing": failing}
    cache.write_text(json.dumps(doc, indent=1))
    return doc


# ---------------------------------------------------------------- classification helpers
def detail_for(run: dict, f2p_req: dict[str, str], p2p: list[str]) -> tuple[dict, dict]:
    """Shape a local run like the judge output that attribution.classify expects."""
    if run["status"] == "patch_failed":
        return {"patch_ok": 0}, {}
    if run["status"] != "ok":
        return {"judge_error": run["status"], "patch_ok": 1}, {}
    out = run["outcomes"]
    scen = {t: {"pass": out.get(t) == "passed", "req": [r], "why": out.get(t, "missing")} for t, r in f2p_req.items()}
    reg = {t: out.get(t) == "passed" for t in p2p if t not in f2p_req}
    return {"patch_ok": 1, "export_ok": 1}, {"feature": {"run": {}, "scenarios": scen}, "regression": {"tests": reg}}


def classify_mutant(run: dict, f2p_req: dict[str, str], p2p: list[str]) -> dict:
    if run["status"] != "ok":
        return {"result": "invalid", "why": run["status"]}
    out = run["outcomes"]
    failed_feat = sorted(t for t in f2p_req if out.get(t) != "passed")
    failed_reg = sorted(t for t in p2p if t not in f2p_req and out.get(t) != "passed")
    if not failed_feat and not failed_reg:
        return {"result": "survived"}
    return {"result": "killed", "by_requirements": sorted({f2p_req[t] for t in failed_feat}),
            "feature_tests_failed": len(failed_feat), "regression_failed": len(failed_reg),
            "killed_only_by_regression": not failed_feat}


# ---------------------------------------------------------------- 8. Harbor (organisers' exact command)
def harbor_run(harbor: Path, task: Path, agent: str, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    cmd = [str(harbor), "run", "-p", str(task), "-a", agent, "-k", "1", "-o", str(out), "--no-delete", "-y"]
    t0 = time.time()
    r = sh(cmd, timeout=3600)
    (out / "harbor.stdout.log").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr)
    results = [p for p in out.rglob("result.json") if p.parent.parent.parent == out]
    rewards, errors = [], []
    for p in results:
        d = json.loads(p.read_text())
        rewards.append(((d.get("verifier_result") or {}).get("rewards") or {}).get("reward"))
        if d.get("exception_info"):
            errors.append(d["exception_info"].get("exception_type"))
    return {"command": f"harbor run -p <task> -a {agent} -k 1 -o <out> --no-delete -y", "exit": r.returncode,
            "seconds": round(time.time() - t0, 1), "trials": len(results), "rewards": rewards, "errors": errors}
