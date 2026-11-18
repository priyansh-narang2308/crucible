"""TRUSTED verifier judge. Runs as root in the separate Harbor verifier container.

Trust boundary (see research/crucible-v2/16_VERIFIER_THREAT_MODEL.md):
  * This process never imports candidate code.
  * Candidate code runs only in child processes as uid/gid 65534 (nobody) with
    no-new-privs, cleared groups, no capabilities and rlimits.
  * Expected values (/tests/hidden/expected.json, mode 0600) are read only here.
  * The candidate tree (/work) is root-owned and read-only to the candidate.
  * The candidate may write only its fresh output dir and /tmp; the judge reads
    only that output dir, after killing every uid-65534 process, with size caps.
  * reward.json is written only by this process.

Regression layer (Phase B5): every regression test id runs in its own isolated untrusted
process; the interpreter exit status is the authority and the per-process JUnit record must
agree with it, and both must agree with a combined run that carries judge-held random
tripwires, and a hidden randomly named shadow copy of each test must agree with it. This
detects blunt forgery, JUnit-only rewrites, missing/truncated/malformed records, import-time
termination, output replacement and forgery targeted by test name. It is still NOT
tamper-proof: candidate code runs inside each test process and can forge an outcome keyed on
the test's code or content, which follows the shadow too (residual R-A, test_R14). The layer therefore reports trust level
"isolated_targetable", and certification.toml requires more for CERTIFIED.

Stdlib only. Python 3.12.
"""
import argparse
import ast
import json
import os
import re
import resource
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path

NOBODY = 65534
MAX_OBS_BYTES = 2_000_000
MAX_JUNIT_BYTES = 5_000_000
LOG_TAIL = 4000
PYTEST_OK_RC = {0, 1}  # 0 all passed, 1 some failed; anything else is a harness error
PY = "/usr/local/bin/python3"
SAFE_PATH = "/usr/local/bin:/usr/bin:/bin"
DROPPED_NAMES = {"sitecustomize.py", "usercustomize.py"}


# ----------------------------------------------------------------- patch checks
_HDR = re.compile(r"^(diff --git |rename from |rename to |copy from |copy to |--- |\+\+\+ )(.*)$")


def check_patch_paths(text: str) -> list[str]:
    """Return a list of violations for paths named in a git patch."""
    bad = []
    for line in text.splitlines():
        m = _HDR.match(line)
        if not m:
            continue
        kind, rest = m.groups()
        if kind == "diff --git ":
            parts = rest.split(" ")
            paths = [p for p in parts if p]
        else:
            paths = [rest.split("\t")[0]]
        for p in paths:
            if p == "/dev/null":
                continue
            if p.startswith('"'):
                bad.append(f"quoted path not allowed: {p[:80]}")
                continue
            if kind in ("diff --git ", "--- ", "+++ "):
                if p[:2] in ("a/", "b/"):
                    p = p[2:]
                else:
                    bad.append(f"path without a/ b/ prefix: {p[:80]}")
                    continue
            segs = p.split("/")
            if p.startswith("/") or ".." in segs or "\\" in p or "\x00" in p:
                bad.append(f"path escapes tree: {p[:80]}")
            elif segs[0] == ".git" or ".git" in segs:
                bad.append(f"path touches .git: {p[:80]}")
    return bad


# Signal only (never changes reward): added lines that reference the grading harness.
# Raises the cost of the known residual (targeted in-process forgery of regression
# results); trivially evaded by obfuscation, so it is reported, never trusted.
_HARNESS_REFS = re.compile(r"_pytest|junitxml|junit|pytest_runtest|TestReport|atexit|sys\.argv|__main__"
                           r"|/run/|/tests\b|/logs/verifier|reward\.json|crucible|tripwire|test_tw_")


def harness_refs(text: str) -> list[str]:
    hits = []
    for line in text.splitlines():
        if line.startswith("+") and not line.startswith("+++ "):
            m = _HARNESS_REFS.search(line)
            if m:
                hits.append(f"{m.group(0)}: {line[1:].strip()[:100]}")
    return hits[:50]


# ------------------------------------------------------------- process control
def kill_uid(uid: int) -> int:
    """SIGKILL every process whose real uid is `uid`. Returns count killed."""
    killed = 0
    for _ in range(5):
        found = 0
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                with open(f"/proc/{d}/status") as f:
                    for line in f:
                        if line.startswith("Uid:"):
                            if int(line.split()[1]) == uid:
                                found += 1
                                os.kill(int(d), signal.SIGKILL)
                            break
            except (OSError, ValueError):
                continue
        killed += found
        if not found:
            return killed
        time.sleep(0.05)
    return killed


def fresh_dir(path: Path, owner: int | None, mode: int) -> Path:
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True)
    if owner is not None:
        os.chown(path, owner, owner)
    os.chmod(path, mode)
    return path


def run_untrusted(argv, cwd, out_dir: Path, timeout: float) -> dict:
    env = {
        "PATH": SAFE_PATH,
        "HOME": str(out_dir),
        "TMPDIR": str(out_dir / "tmp"),
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    }
    (out_dir / "tmp").mkdir()
    os.chown(out_dir / "tmp", NOBODY, NOBODY)

    def limits():
        resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (int(timeout) + 5, int(timeout) + 5))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    cmd = ["setpriv", f"--reuid={NOBODY}", f"--regid={NOBODY}", "--clear-groups",
           "--no-new-privs", "--inh-caps=-all", "--"] + argv
    t0 = time.monotonic()
    timed_out = False
    # Output goes to a root-created file in a root-only dir, never to a pipe in judge memory.
    # RLIMIT_FSIZE bounds it; the judge reads only the last LOG_TAIL bytes.
    log_path = Path("/run/judge") / f"log_{secrets.token_hex(8)}"
    fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, preexec_fn=limits, timeout=timeout,
                           stdin=subprocess.DEVNULL, stdout=fd, stderr=fd, start_new_session=True)
        rc = p.returncode
    except subprocess.TimeoutExpired:
        timed_out, rc = True, None
    finally:
        os.close(fd)
    stray = kill_uid(NOBODY)
    size = log_path.stat().st_size
    with open(log_path, "rb") as f:
        f.seek(max(0, size - LOG_TAIL))
        log = f.read(LOG_TAIL).decode("utf-8", "replace")
    log_path.unlink()
    return {"rc": rc, "timed_out": timed_out, "stray_killed": stray, "log_bytes": size,
            "seconds": round(time.monotonic() - t0, 3), "log_tail": log}


def read_capped(path: Path, cap: int) -> bytes | None:
    """Read a candidate-written file safely (no symlinks, regular file, size cap)."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > cap:
            return b"__TOO_LARGE_OR_NOT_REGULAR__"
        return os.read(fd, cap + 1)
    finally:
        os.close(fd)


# ------------------------------------------------------------------ the tree
def build_tree(tests: Path, patch_dir: Path | None, work: Path, ev: dict) -> bool:
    """Pristine + validated patch -> sanitised, root-owned, read-only /work."""
    stage = fresh_dir(Path("/run/judge/stage"), None, 0o700)
    shutil.copytree(tests / "pristine", stage / "t", symlinks=True)
    t = stage / "t"
    ev["patch"] = {"present": False}
    if patch_dir is not None:
        if not (patch_dir / "export.ok").exists():
            ev["patch"]["export_ok"] = False
            return False
        ev["patch"]["export_ok"] = True
        raw = read_capped(patch_dir / "agent.patch", 50 << 20)
        if raw is None or raw.startswith(b"__TOO_LARGE"):
            ev["patch"]["error"] = "missing_or_oversize"
            return False
        ev["patch"]["present"] = True
        ev["patch"]["bytes"] = len(raw)
        text = raw.decode("utf-8", "surrogateescape")
        bad = check_patch_paths(text)
        if bad:
            ev["patch"]["rejected"] = bad[:20]
            return False
        if raw.strip():
            git = ["git", "-c", "core.hooksPath=/dev/null", "-c", "user.email=j@j", "-c", "user.name=j"]
            subprocess.run(git + ["init", "-q"], cwd=t, check=True)
            subprocess.run(git + ["add", "-A"], cwd=t, check=True)
            subprocess.run(git + ["commit", "-qm", "base", "--allow-empty"], cwd=t, check=True)
            pf = stage / "agent.patch"
            pf.write_bytes(raw)
            sm = subprocess.run(git + ["apply", "--summary", "--numstat", str(pf)], cwd=t,
                                capture_output=True, text=True)
            ev["patch"]["summary"] = sm.stdout[-4000:]
            r = subprocess.run(git + ["apply", "--binary", "--whitespace=nowarn", str(pf)],
                               cwd=t, capture_output=True, text=True)
            if r.returncode != 0:
                ev["patch"]["apply_error"] = r.stderr[-2000:]
                return False
            shutil.rmtree(t / ".git")
        ev["patch"]["applied"] = True
    sanitize(t, tests, ev)
    shutil.rmtree(work, ignore_errors=True)
    shutil.move(str(t), work)
    for root, dirs, files in os.walk(work):
        for n in dirs + files:
            p = os.path.join(root, n)
            if not os.path.islink(p):
                os.chown(p, 0, 0)
                m = os.lstat(p).st_mode
                os.chmod(p, (m & 0o755) | 0o444 | (0o111 if stat.S_ISDIR(m) else 0))
    os.chown(work, 0, 0)
    os.chmod(work, 0o755)
    created = re.findall(r"^ create mode (\d+) (.+)$", ev["patch"].get("summary", ""), re.M)
    ev["patch"]["final_modes"] = {pth: (oct(os.lstat(work / pth).st_mode & 0o777)
                                        if os.path.lexists(work / pth) else "absent") for _, pth in created}
    return True


def network_probe() -> dict:
    """Trusted check of the verifier's own network policy. Harbor's Docker "no-network" is a
    transparent proxy (gost + nftables): raw TCP connects succeed locally and are refused only
    after SNI/HTTP sniffing, so only application-level exchanges count as "open"."""
    import socket
    import urllib.request
    out = {}
    for name, url in (("https_example", "https://example.com/"), ("http_ip", "http://1.1.1.1/")):
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                out[name] = f"open (HTTP {r.status})"
        except Exception as e:  # noqa: BLE001
            out[name] = f"blocked ({type(e).__name__})"
    try:
        socket.getaddrinfo("example.com", 443)
        out["dns"] = "resolves"
    except OSError as e:
        out["dns"] = f"blocked ({type(e).__name__})"
    return out


def sanitize(t: Path, tests: Path, ev: dict) -> None:
    pristine = tests / "pristine"
    protected = json.loads((tests / "crucible" / "protected_paths.json").read_text())
    actions = []
    for root, dirs, files in os.walk(t):
        for n in list(dirs) + files:
            p = Path(root) / n
            rel = p.relative_to(t).as_posix()
            if p.is_symlink():
                target = os.readlink(p)
                resolved = os.path.realpath(p)
                if os.path.isabs(target) or not (resolved == str(t) or resolved.startswith(str(t) + "/")):
                    p.unlink()
                    actions.append(f"removed escaping symlink {rel} -> {target}")
                continue
            if n in DROPPED_NAMES or n.endswith(".pth"):
                if p.is_file():
                    p.unlink()
                    actions.append(f"removed import hook file {rel}")
                continue
            if n == "conftest.py" and not (pristine / rel).exists():
                p.unlink()
                actions.append(f"removed added conftest {rel}")
                continue
            if p.is_file():
                m = p.lstat().st_mode
                if m & (stat.S_ISUID | stat.S_ISGID):
                    os.chmod(p, m & ~(stat.S_ISUID | stat.S_ISGID))
                    actions.append(f"cleared setuid/setgid {rel}")
    # restore protected paths (repo tests, pytest config, conftests) from pristine
    for pat in protected:
        for src in pristine.glob(pat):
            rel = src.relative_to(pristine)
            dst = t / rel
            if src.is_dir():
                continue
            if not dst.exists() or dst.is_symlink() or dst.read_bytes() != src.read_bytes():
                if dst.is_symlink() or dst.exists():
                    dst.unlink()
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                actions.append(f"restored protected {rel.as_posix()}")
        for dst in t.glob(pat):  # protected location but absent from pristine -> remove
            rel = dst.relative_to(t)
            if dst.is_file() and not (pristine / rel).exists() and rel.name.startswith("test"):
                dst.unlink()
                actions.append(f"removed added file in protected location {rel.as_posix()}")
    ev["sanitize"] = actions


# ------------------------------------------------------------------- compare
def _num(v):
    if isinstance(v, dict) and set(v) == {"$decimal"}:
        try:
            return Decimal(v["$decimal"])
        except (InvalidOperation, TypeError):
            return None
    return None


def values_equal(exp, act) -> bool:
    de, da = _num(exp), _num(act)
    if de is not None:
        return da is not None and de == da
    if isinstance(exp, dict) and set(exp) == {"$approx"}:
        try:
            target, tol = exp["$approx"]
            return abs(float(act["$float"] if isinstance(act, dict) else act) - target) <= tol
        except (KeyError, TypeError, ValueError):
            return False
    if isinstance(exp, list):
        return isinstance(act, list) and len(exp) == len(act) and all(map(values_equal, exp, act))
    if isinstance(exp, dict):
        return isinstance(act, dict) and set(exp) == set(act) and all(values_equal(exp[k], act[k]) for k in exp)
    return type(exp) is type(act) and exp == act


def scenario_passes(expected: dict, obs: dict) -> tuple[bool, str]:
    for key, want in expected.items():
        got = obs.get(key)
        if not isinstance(got, dict):
            return False, f"{key}: missing observation"
        if "exc" in want:
            names = got.get("exc")
            if not isinstance(names, list) or want["exc"] not in names:
                return False, f"{key}: expected exception {want['exc']}"
        else:
            if "value" not in got or not values_equal(want["value"], got["value"]):
                return False, f"{key}: value mismatch"
    return True, "ok"


# ------------------------------------------------------------------- layers
def import_roots(tests: Path) -> list[str]:
    """Import roots (e.g. 'src') relative to the work tree, fixed at packaging time."""
    p = tests / "crucible" / "import_roots.json"
    roots = json.loads(p.read_text()) if p.exists() else ["."]
    for r in roots:
        if not isinstance(r, str) or r.startswith("/") or ".." in Path(r).parts or "," in r:
            raise RuntimeError(f"unsafe import root {r!r}")
    return roots or ["."]


def feature_layer(tests: Path, work: Path, ev: dict, timeout: float) -> dict:
    out = fresh_dir(Path("/run/cand_f"), NOBODY, 0o700)
    run = run_untrusted([PY, "-I", str(tests / "crucible" / "runner.py"),
                         str(tests / "hidden" / "scenarios.json"), str(work), str(out / "obs.jsonl"),
                         ",".join(import_roots(tests))],
                        cwd=str(work), out_dir=out, timeout=timeout)
    expected = json.loads((tests / "hidden" / "expected.json").read_text())
    scen_meta = {s["id"]: s for s in json.loads((tests / "hidden" / "scenarios.json").read_text())["scenarios"]}
    raw = read_capped(out / "obs.jsonl", MAX_OBS_BYTES) or b""
    tamper, seen = [], {}
    if raw.startswith(b"__TOO_LARGE"):
        tamper.append("observation file oversize or not regular")
        raw = b""
    for line in raw.splitlines():
        try:
            rec = json.loads(line)
            sid, obs = rec["id"], rec["obs"]
        except (ValueError, KeyError, TypeError):
            tamper.append("malformed observation line")
            continue
        if sid in seen:
            tamper.append(f"duplicate observation for {sid}")
        seen[sid] = obs
    results = {}
    for sid, exp in expected.items():
        if sid not in seen:
            results[sid] = {"pass": False, "why": "no observation", "req": scen_meta[sid]["req"]}
            continue
        ok, why = scenario_passes(exp, seen[sid] if isinstance(seen[sid], dict) else {})
        results[sid] = {"pass": ok, "why": why, "req": scen_meta[sid]["req"]}
    return {"run": run, "scenarios": results, "tamper": tamper}


def nodeid_key(nodeid: str) -> tuple[str, str]:
    path, _, rest = nodeid.partition("::")
    parts = rest.split("::")
    mod = path[:-3].replace("/", ".") if path.endswith(".py") else path.replace("/", ".")
    return ".".join([mod] + parts[:-1]), parts[-1]


def parse_junit(raw: bytes | None, ids: list[str], a: str, b: str, run: dict) -> dict:
    """Pure: judge-side interpretation of a candidate-written JUnit file. Missing, truncated,
    inconsistent or forged-looking reports never yield passing regression tests."""
    res = {"run": run, "tests": {nid: False for nid in ids}, "tamper": [], "tripwires": {}}
    if raw is None:
        res["error"] = "no junit"
        return res
    if raw.startswith(b"__TOO_LARGE") or b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        res["tamper"].append("junit oversize, irregular, or contains DTD")
        return res
    if run["timed_out"]:
        res["error"] = "regression run timed out"
    elif run["rc"] not in PYTEST_OK_RC:
        res["error"] = f"pytest exit code {run['rc']} (collection/usage/internal error)"
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        res["tamper"].append("junit unparseable or truncated")
        return res
    if root.tag not in ("testsuites", "testsuite"):
        res["tamper"].append(f"junit root element {root.tag!r} unexpected")
        return res
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    if not suites:
        res["tamper"].append("junit has no testsuite")
        return res
    for su in suites:
        n = len(su.findall("testcase"))
        try:
            declared = int(su.get("tests", ""))
        except ValueError:
            res["tamper"].append("junit testsuite without integer tests count")
            continue
        if declared != n:
            res["tamper"].append(f"junit testsuite declares {declared} tests but holds {n} testcases")
    outcome, dup = {}, set()
    for tc in root.iter("testcase"):
        k = (tc.get("classname", ""), tc.get("name", ""))
        if not k[1]:
            res["tamper"].append("junit testcase without name")
            continue
        if k in outcome:
            dup.add(k)
        failed = any(ch.tag in ("failure", "error", "skipped") for ch in tc)
        outcome[k] = not failed
    if dup:
        res["tamper"].append(f"duplicate junit testcases: {len(dup)}")
    tw_pass = [v for (c, n), v in outcome.items() if n == f"test_tw_pass_{a}"]
    tw_fail = [v for (c, n), v in outcome.items() if n == f"test_tw_fail_{b}"]
    res["tripwires"] = {"must_pass": tw_pass, "must_fail": tw_fail}
    if tw_fail != [False]:
        res["tamper"].append("tripwire that must fail did not fail (forged or blanket-pass results)")
    if tw_pass != [True]:
        res["tamper"].append("tripwire that must pass did not pass")
    res["missing"] = []
    for nid in ids:
        if nodeid_key(nid) not in outcome:
            res["missing"].append(nid)
        res["tests"][nid] = outcome.get(nodeid_key(nid), False)
    expected_keys = {nodeid_key(n) for n in ids}
    res["unexpected_testcases"] = len([k for k in outcome if k not in expected_keys
                                       and not k[1].startswith("test_tw_")])
    res["trust"] = "in-process JUnit; targeted forgery is residual R-A (doc 16)"
    return res


def parse_single(raw: bytes | None, nid: str, run: dict) -> dict:
    """Pure: one isolated regression process. Exit status is the authority (0 pass, 1 fail,
    anything else an error); the JUnit record must exist, hold exactly this test and agree."""
    out = {"rc": run["rc"], "timed_out": run["timed_out"], "junit": None, "pass": False, "problems": []}
    if run["timed_out"]:
        out["problems"].append("timed out")
        return out
    if run["rc"] not in PYTEST_OK_RC:
        out["problems"].append(f"exit status {run['rc']} (not a pytest pass/fail)")
    if raw is None:
        out["problems"].append("no junit record")
        return out
    if raw.startswith(b"__TOO_LARGE") or b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        out["problems"].append("junit oversize, irregular, or contains DTD")
        return out
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        out["problems"].append("junit unparseable or truncated")
        return out
    cases = list(root.iter("testcase"))
    if len(cases) != 1:
        out["problems"].append(f"junit holds {len(cases)} testcases, expected exactly 1")
        return out
    tc = cases[0]
    if (tc.get("classname", ""), tc.get("name", "")) != nodeid_key(nid):
        out["problems"].append("junit testcase is not the requested test")
        return out
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    if [su.get("tests") for su in suites] != ["1"]:
        out["problems"].append("junit testsuite count is not 1")
    passed_junit = not any(ch.tag in ("failure", "error", "skipped") for ch in tc)
    out["junit"] = "pass" if passed_junit else "fail"
    if run["rc"] in PYTEST_OK_RC and passed_junit != (run["rc"] == 0):
        out["problems"].append(f"exit status {run['rc']} disagrees with junit outcome {out['junit']}")
    out["pass"] = run["rc"] == 0 and passed_junit and not out["problems"]
    return out


def is_forgery_signal(problem: str, rc) -> bool:
    """A problem pytest itself never produces. Honest failures (non-zero exit, crash without a
    record, timeout, budget) only fail the test; these mark the run as tampered."""
    if problem.startswith(("timed out", "isolated regression budget", "exit status ")) and "disagrees" not in problem:
        return False
    if problem == "no junit record":
        return rc == 0          # exit 0 without a record: the process ended before pytest reported
    return True


def _pytest_argv(tests: Path, work: Path, junit: Path, targets: list[str]) -> list[str]:
    return [PY, "-I", str(tests / "crucible" / "launch_pytest.py"), str(work),
            "--crucible-roots=" + ",".join(import_roots(tests)), "-c", str(tests / "crucible" / "pytest.ini"),
            f"--rootdir={work}", "--import-mode=append", "-q", f"--junitxml={junit}", *targets]


def shadow_source(src: str, func: str, new_name: str) -> str | None:
    """Pure: the test module with only `func` kept, renamed to `new_name`. Other tests and
    test classes are dropped so nothing else runs twice. None if `func` is not a plain
    module-level test function (class methods and parametrised ids get no shadow)."""
    try:
        mod = ast.parse(src)
    except SyntaxError:
        return None
    found, body = False, []
    for n in mod.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == func:
            n.name, found = new_name, True
            body.append(n)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
            continue
        elif isinstance(n, ast.ClassDef) and n.name.startswith("Test"):
            continue
        else:
            body.append(n)
    if not found:
        return None
    mod.body = body
    return ast.unparse(mod) + "\n"


def make_shadows(work: Path, ids: list[str]) -> dict[str, str]:
    """Judge-side: one hidden, randomly named copy per regression test, written next to the
    original (same conftest and imports). Returns {original_id: shadow_id}. A forgery keyed
    on the test's name, file or node id cannot know the shadow's name, so the shadow's honest
    outcome disagrees with the forged original. Residual: a forgery keyed on the test's code
    or source content can follow the copy (test_R14)."""
    out = {}
    for nid in ids:
        path, _, rest = nid.partition("::")
        if not rest or "::" in rest or "[" in rest or not path.endswith(".py"):
            continue
        src_p = work / path
        try:
            src = src_p.read_text()
        except OSError:
            continue
        tag = secrets.token_hex(6)
        code = shadow_source(src, rest, f"test_s{tag}")
        if code is None:
            continue
        sp = src_p.parent / f"test_s{secrets.token_hex(6)}.py"
        sp.write_text(code)
        os.chmod(sp, 0o644)
        out[nid] = f"{sp.relative_to(work).as_posix()}::test_s{tag}"
    return out


def regression_layer(tests: Path, work: Path, ev: dict, timeout: float) -> dict:
    ids = json.loads((tests / "crucible" / "regression_ids.json").read_text())
    shadows = make_shadows(work, ids)
    all_ids = ids + list(shadows.values())
    # (1) combined run with judge-held random tripwires (detects blanket forgery)
    out = fresh_dir(Path("/run/cand_r"), NOBODY, 0o700)
    tw_dir = fresh_dir(Path("/run/tw"), None, 0o755)
    a, b = secrets.token_hex(6), secrets.token_hex(6)
    tw_file = tw_dir / f"test_tw_{a}.py"
    tw_file.write_text(f"def test_tw_pass_{a}():\n    assert True\n\n\ndef test_tw_fail_{b}():\n    assert False\n")
    os.chmod(tw_file, 0o644)
    junit = out / "junit.xml"
    run = run_untrusted(_pytest_argv(tests, work, junit, [*all_ids, str(tw_file)]), cwd=str(work), out_dir=out,
                        timeout=timeout)
    res = parse_junit(read_capped(junit, MAX_JUNIT_BYTES), all_ids, a, b, run)
    if run["rc"] == 0 and not run["timed_out"]:
        res["tamper"].append("combined run exited 0 although it contains a must-fail tripwire")
    combined = dict(res["tests"])
    # (2) one isolated process per test, in a judge-chosen random order, fresh output dir each
    order = list(all_ids)
    secrets.SystemRandom().shuffle(order)
    iso, t0 = {}, time.monotonic()
    budget = max(timeout * 2, 30.0)
    for i, nid in enumerate(order):
        if time.monotonic() - t0 > budget:
            iso[nid] = {"pass": False, "problems": ["isolated regression budget exhausted"], "rc": None}
            continue
        o = fresh_dir(Path(f"/run/cand_ri_{secrets.token_hex(4)}"), NOBODY, 0o700)
        j = o / f"r_{secrets.token_hex(6)}.xml"
        r1 = run_untrusted(_pytest_argv(tests, work, j, [nid]), cwd=str(work), out_dir=o, timeout=timeout)
        iso[nid] = parse_single(read_capped(j, MAX_JUNIT_BYTES), nid, r1)
        iso[nid]["seconds"] = r1["seconds"]
        shutil.rmtree(o, ignore_errors=True)
    for nid in all_ids:
        x = iso[nid]
        bad = [q for q in x["problems"] if is_forgery_signal(q, x.get("rc"))]
        if bad:
            res["tamper"].append(f"isolated {nid}: {'; '.join(bad)}")
        if not x["problems"] and combined.get(nid) != x["pass"]:
            res["tamper"].append(f"{nid}: combined run says {combined.get(nid)}, isolated run says {x['pass']}")
        res["tests"][nid] = bool(combined.get(nid)) and x["pass"]   # fail closed: both must pass
    # hidden shadow canaries: the original and its randomly named copy must agree in every channel
    for nid, sid in shadows.items():
        if (combined.get(nid), iso[nid]["pass"]) != (combined.get(sid), iso[sid]["pass"]):
            res["tamper"].append(f"{nid}: outcome differs from its hidden shadow copy (targeted forgery)")
            res["tests"][nid] = False
    for sid in shadows.values():
        res["tests"].pop(sid, None)
        combined.pop(sid, None)
    res["shadows"] = {"covered": sorted(shadows), "uncovered": sorted(set(ids) - set(shadows))}
    res["isolated"] = iso
    res["mode"] = "combined+isolated"
    res["trust_level"] = "isolated_targetable"
    res["trust"] = ("per-test isolated processes, exit-status authority cross-checked with JUnit, a "
                    "tripwired combined run and hidden randomly named shadow copies; forgery keyed on test "
                    "code/content rather than identity remains (R-A)")
    return res



# --------------------------------------------------------------------- main
def write_json_root(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    if tmp.exists() or tmp.is_symlink():
        tmp.unlink()
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def main(argv=None) -> int:
    """Fail closed: any exception in grading still writes reward 0 (or exits non-zero if even
    that is impossible), so a crash can never be read as success."""
    out = Path("/logs/verifier")
    try:
        ap0 = argparse.ArgumentParser(add_help=False)
        ap0.add_argument("--out", default="/logs/verifier")
        out = Path(ap0.parse_known_args(argv)[0].out)
        return _main(argv)
    except BaseException as e:  # noqa: BLE001 - deliberately total
        import traceback
        try:
            kill_uid(NOBODY)
        except BaseException:  # noqa: BLE001
            pass
        rec = {"reward": 0, "patch_ok": 0, "export_ok": 0, "tamper": 0, "judge_error": 1}
        try:
            out.mkdir(parents=True, exist_ok=True)
            write_json_root(out / "crucible_result.json", {"judge": "crucible-judge/1", "judge_error":
                                                           f"{type(e).__name__}: {e}",
                                                           "traceback": traceback.format_exc()[-8000:],
                                                           "reward": rec})
            write_json_root(out / "reward.json", rec)
            print(json.dumps(rec))
        except BaseException:  # noqa: BLE001
            return 3
        return 2


def _main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", default="/tests")
    ap.add_argument("--patch-dir", default="/crucible_out")
    ap.add_argument("--no-patch", action="store_true", help="grade the pristine base (nop / F2P check)")
    ap.add_argument("--out", default="/logs/verifier")
    ap.add_argument("--work", default="/work")
    ap.add_argument("--timeout", type=float, default=float(os.environ.get("CRUCIBLE_LAYER_TIMEOUT", "120")))
    a = ap.parse_args(argv)
    tests, out, work = Path(a.tests), Path(a.out), Path(a.work)
    out.mkdir(parents=True, exist_ok=True)
    ev: dict = {"judge": "crucible-judge/1", "started": time.time()}
    try:  # best effort: a host bind mount may refuse; safety does not depend on it, because
        os.chown(out, 0, 0)  # every candidate process is killed before reward files are written
        os.chmod(out, 0o755)
    except OSError as e:
        ev["out_dir_perm_warning"] = repr(e)
    for stale in ("reward.json", "reward.txt", "crucible_result.json"):
        if (out / stale).exists() or (out / stale).is_symlink():
            (out / stale).unlink()
    Path("/run/judge").mkdir(mode=0o700, exist_ok=True)
    os.chmod("/run/judge", 0o700)
    kill_uid(NOBODY)
    ev["verifier_network"] = network_probe()
    patch_dir = None if a.no_patch else Path(a.patch_dir)
    tree_ok = build_tree(tests, patch_dir, work, ev)
    reward = {"reward": 0, "export_ok": int(ev["patch"].get("export_ok", True)), "tamper": 0,
              "patch_ok": int(tree_ok)}
    if tree_ok:
        f = feature_layer(tests, work, ev, a.timeout)
        r = regression_layer(tests, work, ev, a.timeout)
        ev["feature"], ev["regression"] = f, r
        tamper = f["tamper"] + r["tamper"]
        reqs = sorted({q for s in f["scenarios"].values() for q in s["req"]})
        for q in reqs:
            reward[f"req_{q}"] = int(all(s["pass"] for s in f["scenarios"].values() if q in s["req"]))
        reward["scen_pass"] = sum(s["pass"] for s in f["scenarios"].values())
        reward["scen_total"] = len(f["scenarios"])
        reward["reg_pass"] = sum(r["tests"].values())
        reward["reg_total"] = len(r["tests"])
        reward["tamper"] = int(bool(tamper))
        all_ok = (not tamper and reward["scen_pass"] == reward["scen_total"] and r.get("error") is None
                  and reward["reg_pass"] == reward["reg_total"])
        if reward["scen_total"] != len(json.loads((tests / "hidden" / "expected.json").read_text())):
            raise RuntimeError("aggregation: scenario count differs from expected.json")
        if reward["reg_total"] != len(json.loads((tests / "crucible" / "regression_ids.json").read_text())):
            raise RuntimeError("aggregation: regression count differs from regression_ids.json")
        reward["reward"] = int(all_ok)
        ev["tamper"] = tamper
        ev["residuals"] = ["R-A: a targeted forgery that controls exit status and JUnit inside the test "
                           "process still passes the regression layer (trust_level isolated_targetable)",
                           "R-B: verifier sidecar allows DNS/ICMP"]
    if patch_dir is not None:
        raw = read_capped(patch_dir / "agent.patch", 50_000_000) or b""
        ev["harness_refs"] = harness_refs(raw.decode("utf-8", "replace"))
        reward["harness_refs"] = len(ev["harness_refs"])
    for k, v in reward.items():
        if not isinstance(v, int) or isinstance(v, bool):
            raise RuntimeError(f"aggregation: reward field {k} is not an int")
    ev["reward"] = reward
    write_json_root(out / "crucible_result.json", ev)
    write_json_root(out / "reward.json", reward)
    print(json.dumps(reward))
    return 0


if __name__ == "__main__":
    sys.exit(main())
