"""Repository profiler (Python repositories only).

Static profile: language, frameworks, dependency manager, lockfiles, test framework and
command, build backend, import roots, important modules, starting version and execution
requirements. Dynamic profile (Docker): the test baseline run N times in the same image the
reference and verifier use, giving stable-pass ids (regression obligations), stable failures
and flaky tests.

The project itself is NEVER installed into either image: an installed copy in site-packages
would shadow the candidate tree that the verifier puts on sys.path. Only its dependencies
are installed, and the import roots are put on sys.path instead.
"""
from __future__ import annotations

import ast
import configparser
import hashlib
import json
import re
import subprocess
import tomllib
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from crucible import repo as R

FRAMEWORKS = {"django": "django", "flask": "flask", "fastapi": "fastapi", "starlette": "starlette",
              "sqlalchemy": "sqlalchemy", "pydantic": "pydantic", "click": "click", "typer": "typer",
              "numpy": "numpy", "pandas": "pandas", "aiohttp": "aiohttp", "celery": "celery"}
TEST_TOOLS = {"pytest", "hypothesis", "tox", "nox", "pytest-asyncio", "pytest-django", "coverage"}
SKIP_DIRS = R.CACHE_DIRS | {".git", "build", "dist", "docs", "doc", "examples"}


class ProfileError(RuntimeError):
    pass


@dataclass
class Profile:
    root: str
    language: str
    python_files: int
    other_languages: dict[str, int]
    dependency_manager: str
    lockfiles: list[str]
    requires_python: str | None
    dependencies: list[str]
    test_dependencies: list[str]
    frameworks: list[str]
    test_framework: str
    test_command: list[str]
    test_paths: list[str]
    pytest_plugins_required: list[str]
    build_backend: str | None
    build_command: list[str] | None
    import_roots: list[str]
    packages: list[str]
    important_modules: list[dict]
    version: str | None
    execution_requirements: list[str]
    warnings: list[str] = field(default_factory=list)
    baseline: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _read_toml(p: Path) -> dict:
    try:
        return tomllib.loads(p.read_text())
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _req_name(spec: str) -> str:
    return re.split(r"[\s<>=!~;\[@(]", spec.strip(), maxsplit=1)[0].lower().replace("_", "-")


def _walk_py(root: Path):
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel.parts[:-1]):
            continue
        yield p


def _requirements_files(root: Path) -> list[Path]:
    pats = ["requirements*.txt", "requirements/*.txt", "requirements*.in", "constraints*.txt"]
    out = []
    for pat in pats:
        out += sorted(root.glob(pat))
    return out


def _parse_requirements(p: Path, seen: set | None = None) -> tuple[list[str], list[str]]:
    """(requirements, problems) — follows -r includes, drops editable/self installs."""
    seen = seen or set()
    reqs, probs = [], []
    if p in seen or not p.exists():
        return reqs, probs
    seen.add(p)
    for raw in p.read_text().splitlines():
        ln = raw.split(" #")[0].strip()
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith(("-r ", "--requirement ")):
            r2, p2 = _parse_requirements(p.parent / ln.split(None, 1)[1], seen)
            reqs += r2
            probs += p2
        elif ln.startswith(("-e", "--editable")) or ln in (".", "./") or ln.startswith(("file:", "./", "../")):
            probs.append(f"{p.name}: dropped local/editable install {ln!r} (project is never installed)")
        elif ln.startswith("-"):
            probs.append(f"{p.name}: option line kept out of install {ln!r}")
        else:
            reqs.append(ln)
    return reqs, probs


def _import_roots(root: Path, py: dict) -> tuple[list[str], list[str]]:
    pkgs, roots = [], []
    for base in (root / "src", root):
        if not base.is_dir():
            continue
        found = [d.name for d in sorted(base.iterdir())
                 if d.is_dir() and (d / "__init__.py").exists() and d.name not in SKIP_DIRS
                 and d.name not in ("tests", "test")]
        mods = [f.stem for f in sorted(base.glob("*.py"))
                if f.stem not in ("setup", "conftest", "noxfile", "manage") and base == root / "src"]
        if found or mods:
            rel = "." if base == root else "src"
            roots.append(rel)
            pkgs += found + mods
            if base == root / "src":
                break
    tool = py.get("tool", {})
    pyp = tool.get("pytest", {}).get("ini_options", {}).get("pythonpath")
    for extra in ([pyp] if isinstance(pyp, str) else pyp or []):
        if extra not in roots and not extra.startswith("/") and ".." not in Path(extra).parts:
            roots.append(extra)
    return roots or ["."], sorted(set(pkgs))


def _important_modules(root: Path, packages: list[str], limit: int = 12) -> list[dict]:
    loc, fanin = {}, Counter()
    for p in _walk_py(root):
        rel = p.relative_to(root).as_posix()
        if rel.startswith(("tests/", "test/")) or "/tests/" in rel:
            continue
        try:
            text = p.read_text(errors="replace")
            tree = ast.parse(text)
        except SyntaxError:
            continue
        loc[rel] = sum(1 for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#"))
        for n in ast.walk(tree):
            names = []
            if isinstance(n, ast.Import):
                names = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                names = [n.module]
            for nm in names:
                if nm.split(".")[0] in packages:
                    fanin[nm] += 1
    def modname(rel):
        m = rel[:-3].replace("/", ".")
        m = m[4:] if m.startswith("src.") else m
        return m[:-9] if m.endswith(".__init__") else m
    rows = [{"path": rel, "module": modname(rel), "loc": n, "imported_by": fanin.get(modname(rel), 0)}
            for rel, n in loc.items()]
    rows.sort(key=lambda r: (-(r["imported_by"] * 50 + r["loc"]), r["path"]))
    return rows[:limit]


def _version(root: Path, py: dict, packages: list[str]) -> str | None:
    v = py.get("project", {}).get("version") or py.get("tool", {}).get("poetry", {}).get("version")
    if v:
        return str(v)
    for pkg in packages:
        for base in (root / "src" / pkg, root / pkg):
            for f in ("__init__.py", "_version.py", "__about__.py", "version.py"):
                p = base / f
                if p.exists():
                    m = re.search(r"""__version__\s*=\s*['"]([^'"]+)['"]""", p.read_text(errors="replace"))
                    if m:
                        return m.group(1)
    cfg = root / "setup.cfg"
    if cfg.exists():
        cp = configparser.ConfigParser()
        try:
            cp.read_string(cfg.read_text())
            return cp.get("metadata", "version", fallback=None)
        except configparser.Error:
            return None
    return None


def profile_static(root: Path) -> Profile:
    root = Path(root)
    py_files = list(_walk_py(root))
    other = Counter(p.suffix for p in root.rglob("*") if p.is_file() and p.suffix in
                    (".js", ".ts", ".go", ".rs", ".java", ".rb", ".c", ".cpp", ".pyx")
                    and not any(x in SKIP_DIRS for x in p.relative_to(root).parts))
    if not py_files:
        raise ProfileError("no Python source found; only Python repositories are supported")
    pyproject = _read_toml(root / "pyproject.toml")
    proj = pyproject.get("project", {})
    tool = pyproject.get("tool", {})
    warnings: list[str] = []

    lockfiles = [n for n in ("uv.lock", "poetry.lock", "Pipfile.lock", "pdm.lock") if (root / n).exists()]
    reqfiles = _requirements_files(root)
    if (root / "uv.lock").exists():
        mgr = "uv"
    elif (root / "poetry.lock").exists() or "poetry" in tool:
        mgr = "poetry"
    elif (root / "Pipfile.lock").exists() or (root / "Pipfile").exists():
        mgr = "pipenv"
    elif (root / "pdm.lock").exists():
        mgr = "pdm"
    elif reqfiles:
        mgr = "pip-requirements"
    elif proj:
        mgr = "pep621"
    elif (root / "setup.py").exists() or (root / "setup.cfg").exists():
        mgr = "setuptools"
    else:
        mgr = "none"
    lockfiles += [p.relative_to(root).as_posix() for p in reqfiles]

    deps = list(proj.get("dependencies", []))
    test_deps: list[str] = []
    for grp, items in (pyproject.get("dependency-groups", {}) or {}).items():
        if grp in ("dev", "test", "tests", "testing"):
            test_deps += [x for x in items if isinstance(x, str)]
    for grp, items in (proj.get("optional-dependencies", {}) or {}).items():
        if grp in ("dev", "test", "tests", "testing"):
            test_deps += list(items)
    poetry = tool.get("poetry", {})
    for name, spec in (poetry.get("dependencies", {}) or {}).items():
        if name.lower() != "python":
            deps.append(name if not isinstance(spec, str) or spec == "*" else f"{name}{_poetry_spec(spec)}")
    for gname, g in (poetry.get("group", {}) or {}).items():
        if gname in ("dev", "test"):
            for name, spec in (g.get("dependencies", {}) or {}).items():
                test_deps.append(name if not isinstance(spec, str) or spec == "*" else f"{name}{_poetry_spec(spec)}")
    for rf in reqfiles:
        r, probs = _parse_requirements(rf)
        (test_deps if re.search(r"dev|test", rf.name) else deps).extend(r)
        warnings += probs

    names = {_req_name(d) for d in deps + test_deps}
    frameworks = sorted(v for k, v in FRAMEWORKS.items() if k in names)

    ini_opts = tool.get("pytest", {}).get("ini_options", {})
    test_paths: list[str] = list(ini_opts.get("testpaths", []) or [])
    pytest_cfg = bool(ini_opts) or (root / "pytest.ini").exists() or (root / "conftest.py").exists()
    for cfgname, section in (("setup.cfg", "tool:pytest"), ("tox.ini", "pytest"), ("pytest.ini", "pytest")):
        p = root / cfgname
        if p.exists():
            cp = configparser.ConfigParser()
            try:
                cp.read_string(p.read_text())
            except configparser.Error:
                continue
            if cp.has_section(section):
                pytest_cfg = True
                test_paths = test_paths or cp.get(section, "testpaths", fallback="").split()
    test_files = [p for p in py_files if re.match(r"test_.*\.py$|.*_test\.py$", p.name)]
    has_test_files = bool(test_files)
    ttext = "\n".join(p.read_text(errors="replace") for p in test_files)
    # unittest only when tests are TestCase-based and nothing points at pytest; plain
    # `def test_*` functions or `import pytest` mean pytest.
    uses_unittest_only = (has_test_files and not pytest_cfg and "pytest" not in names
                          and re.search(r"unittest", ttext) is not None
                          and re.search(r"^\s*import pytest|^\s*from pytest|^def test_", ttext, re.M) is None)
    if uses_unittest_only:
        test_framework, cmd = "unittest", ["python", "-m", "unittest", "discover"]
    elif has_test_files or pytest_cfg:
        test_framework, cmd = "pytest", ["python", "-m", "pytest"]
    else:
        test_framework, cmd = "none", []
        warnings.append("no tests found: no regression baseline is possible")
    if not test_paths:
        test_paths = [d for d in ("tests", "test") if (root / d).is_dir()]
    plugins = sorted(n for n in names if n.startswith("pytest-") or n in ("pytest-django",))
    if plugins:
        warnings.append(f"pytest plugins required by the repo: {plugins}; the verifier disables plugin "
                        "autoload, so tests depending on them may fail in the regression layer (R-G)")

    bs = pyproject.get("build-system", {})
    backend = bs.get("build-backend") or ("setuptools.build_meta:__legacy__" if (root / "setup.py").exists() else None)
    build_cmd = ["python", "-m", "build"] if backend else None

    roots, packages = _import_roots(root, pyproject)
    reqs: list[str] = []
    if (root / "setup.py").exists() and re.search(r"ext_modules|Extension\(", (root / "setup.py").read_text(errors="replace")):
        reqs.append("C extensions declared in setup.py: compilation needed (unsupported by the dependency-only install)")
    if other.get(".pyx") or other.get(".c"):
        reqs.append("C/Cython sources present")
    if (root / "docker-compose.yml").exists() or (root / "docker-compose.yaml").exists() or (root / "compose.yaml").exists():
        reqs.append("docker-compose file present: tests may need external services")
    if any((root / n).exists() for n in (".env.example", ".env.sample")):
        reqs.append("environment variables documented in .env.example")
    test_src = "\n".join(p.read_text(errors="replace") for p in py_files if "test" in p.name)
    if re.search(r"subprocess.*['\"]git['\"]|\[\s*['\"]git['\"]", test_src):
        reqs.append("tests invoke the git CLI (provided by the shared system layer)")
    if re.search(r"['\"]docker['\"]", test_src):
        reqs.append("tests invoke the docker CLI (not available inside task images; such tests are skipped or fail)")
    if "django" in frameworks:
        reqs.append("Django settings module needed for tests (DJANGO_SETTINGS_MODULE)")
    if mgr in ("poetry", "pipenv", "pdm") and not lockfiles:
        warnings.append(f"{mgr} project without lockfile: dependency versions are not reproducible")

    return Profile(root=str(root), language="python", python_files=len(py_files), other_languages=dict(other),
                   dependency_manager=mgr, lockfiles=lockfiles, requires_python=proj.get("requires-python"),
                   dependencies=deps, test_dependencies=test_deps, frameworks=frameworks,
                   test_framework=test_framework, test_command=cmd, test_paths=test_paths,
                   pytest_plugins_required=plugins, build_backend=backend, build_command=build_cmd,
                   import_roots=roots, packages=packages, important_modules=_important_modules(root, packages),
                   version=_version(root, pyproject, packages), execution_requirements=reqs, warnings=warnings)


def _poetry_spec(spec: str) -> str:
    if spec.startswith("^"):
        return f">={spec[1:]}"
    if spec.startswith("~"):
        return f"~={spec[1:]}" if spec.count(".") >= 1 else f">={spec[1:]}"
    return spec if spec[:1] in "<>=!~" else f"=={spec}"


def resolve_requirements(root: Path, prof: Profile) -> tuple[str, list[str]]:
    """Exact dependency list to install in BOTH images (never the project itself).
    uv projects: exported from uv.lock (frozen, no network). Others: declared specs."""
    notes = []
    if prof.dependency_manager == "uv":
        r = subprocess.run(["uv", "export", "--frozen", "--no-hashes", "--no-emit-project", "--all-groups",
                            "--no-header", "--no-annotate", "--directory", str(root)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            lines = [ln for ln in r.stdout.splitlines() if ln.strip() and not ln.startswith(("-e", "#", "."))]
            notes.append("exported from uv.lock (frozen)")
            return "\n".join(lines) + ("\n" if lines else ""), notes
        notes.append(f"uv export failed ({r.stderr.strip()[:200]}); falling back to declared specs")
    elif prof.dependency_manager in ("poetry", "pipenv", "pdm"):
        notes.append(f"{prof.dependency_manager} lock not exported; using declared specs (less reproducible)")
    seen, out = set(), []
    for d in prof.dependencies + prof.test_dependencies:
        n = _req_name(d)
        if n and n not in seen and n != _req_name(prof.packages[0] if prof.packages else ""):
            seen.add(n)
            out.append(d)
    return "\n".join(out) + ("\n" if out else ""), notes


def env_setup_snippet() -> str:
    """Dockerfile lines shared by the agent and verifier images (dependencies only)."""
    return ("COPY requirements.crucible.txt /opt/crucible/requirements.crucible.txt\n"
            "RUN pip install --no-cache-dir -r /opt/crucible/requirements.crucible.txt\n")


# ------------------------------------------------------------------ dynamic baseline (Docker)
def _parse_baseline_junit(raw: bytes) -> dict[str, str]:
    out = {}
    root = ET.fromstring(raw)
    for tc in root.iter("testcase"):
        cls, name = tc.get("classname", ""), tc.get("name", "")
        kinds = {ch.tag for ch in tc}
        out[(cls, name)] = "failed" if kinds & {"failure", "error"} else "skipped" if "skipped" in kinds else "passed"
    return out


def _nodeid(cls: str, name: str, root: Path) -> str:
    parts = cls.split(".")
    for i in range(len(parts), 0, -1):
        cand = Path(*parts[:i]).with_suffix(".py")
        if (root / cand).exists():
            return "::".join([cand.as_posix(), *parts[i:], name])
    return f"{cls}::{name}"


def run_baseline(snapshot_dir: Path, prof: Profile, requirements: str, *, base_image: str, runs: int = 3,
                 timeout: int = 900, kind: str = "production", tag: str | None = None) -> dict:
    """Build an image with the dependencies (not the project), run the repo's tests `runs`
    times with no network, and classify each test as stable-pass, stable-fail or flaky."""
    from crucible.judgerun import labels
    import shutil
    import tempfile
    if prof.test_framework != "pytest":
        return {"status": "skipped", "reason": f"test framework {prof.test_framework!r} not supported for baseline"}
    tag = tag or "crucible-baseline:" + hashlib.sha256(requirements.encode() + base_image.encode()).hexdigest()[:12]
    with tempfile.TemporaryDirectory() as td:
        ctx = Path(td)
        from crucible.package import SYSTEM_SETUP, TEST_DEPS
        (ctx / "requirements.crucible.txt").write_text(requirements)
        (ctx / "Dockerfile").write_text(f"FROM {base_image}\n{SYSTEM_SETUP}RUN pip install --no-cache-dir {TEST_DEPS}\n"
                                        + env_setup_snippet())
        # same trusted pytest config, plugin policy and import mode as the verifier's regression layer
        (ctx / "pytest.ini").write_text((Path(__file__).parent / "verifier" / "pytest.ini").read_text())
        b = subprocess.run(["docker", "build", "-q", *labels(kind), "-t", tag, str(ctx)],
                           capture_output=True, text=True)
        if b.returncode != 0:
            return {"status": "environment_error", "reason": "dependency install failed", "log": b.stderr[-3000:]}
        results, logs = [], []
        pp = ":".join(f"/app/{r}".rstrip("/.") or "/app" for r in prof.import_roots)
        for i in range(runs):
            out = ctx / f"o{i}"
            out.mkdir()
            work = ctx / f"w{i}"
            shutil.copytree(snapshot_dir, work, symlinks=True)
            cmd = ["docker", "run", "--rm", "--network", "none", *labels(kind), "-e", f"PYTHONPATH={pp}",
                   "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
                   "-v", f"{work}:/app", "-v", f"{out}:/out", "-v", f"{ctx / 'pytest.ini'}:/opt/crucible.ini:ro",
                   "-w", "/app", tag, "python", "-m", "pytest", "-c", "/opt/crucible.ini", "--rootdir=/app",
                   "--import-mode=append", "-q", "--junitxml=/out/j.xml", *prof.test_paths]
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return {"status": "infrastructure_error", "reason": f"baseline run {i} timed out after {timeout}s"}
            logs.append(r.stdout[-2000:])
            if not (out / "j.xml").exists():
                return {"status": "environment_error", "reason": f"pytest produced no report (rc={r.returncode})",
                        "log": (r.stdout + r.stderr)[-3000:]}
            results.append(_parse_baseline_junit((out / "j.xml").read_bytes()))
    return {"status": "ok", "runs": runs, "image": tag, **classify_baseline(results, Path(snapshot_dir)),
            "note": "regression obligations = stable_pass only; flaky and failing tests are excluded"}


def classify_baseline(results: list[dict], root: Path) -> dict:
    keys = set().union(*results) if results else set()
    stable_pass, stable_fail, flaky, skipped = [], [], [], []
    for k in sorted(keys):
        sts = {res.get(k, "missing") for res in results}
        nid = _nodeid(*k, root)
        if sts == {"passed"}:
            stable_pass.append(nid)
        elif sts == {"skipped"}:
            skipped.append(nid)
        elif sts == {"failed"}:
            stable_fail.append(nid)
        else:
            flaky.append(nid)
    return {"n_tests": len(keys), "stable_pass": stable_pass, "stable_fail": stable_fail,
            "flaky": flaky, "skipped": skipped}


def write_profile(prof: Profile, path: Path) -> None:
    path.write_text(json.dumps(prof.to_dict(), indent=1, sort_keys=True) + "\n")
