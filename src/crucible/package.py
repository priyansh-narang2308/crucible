"""Write a Harbor 0.26.0 task package (separate verifier, collect-hook patch transfer,
trusted judge) from: base repo, reference overlay, contract, regression test ids."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from importlib import resources
from pathlib import Path

from crucible import contract as C
from crucible import repo as R

PY_IMAGE = "python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b"  # index digest, resolved 2026-11-18
TEST_DEPS = "pytest==8.3.3"
# identical system layer for the agent image, the verifier image and the profiler baseline image
SYSTEM_SETUP = "RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*\n"


class PatchError(RuntimeError):
    pass


_G = ["git", "-c", "user.email=c@c", "-c", "user.name=c", "-c", "core.hooksPath=/dev/null",
      "-c", "core.fileMode=true", "-c", "core.autocrlf=false", "-c", "core.symlinks=true",
      "-c", "core.quotePath=false", "-c", "diff.noprefix=false", "-c", "core.attributesFile=/dev/null"]
_IGNORE = shutil.ignore_patterns(".git", *R.CACHE_DIRS, "*.pyc", "*.pyo")


def _copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst, symlinks=True, ignore=_IGNORE, dirs_exist_ok=True)


def diff_trees(base: Path, target: Path) -> str:
    """Binary git diff that turns tree `base` into tree `target` exactly: additions, deletions,
    modifications, renames (-M), binary content, symlinks and the executable bit. Ignore rules
    of the repo are bypassed (`add -f`) so no file is silently dropped. Empty directories cannot
    be represented in a patch (Git does not track them)."""
    with tempfile.TemporaryDirectory() as td:
        t = Path(td) / "t"
        t.mkdir()
        _copy_tree(base, t)
        subprocess.run(_G + ["init", "-q"], cwd=t, check=True)
        subprocess.run(_G + ["add", "-A", "-f"], cwd=t, check=True)
        subprocess.run(_G + ["commit", "-q", "--allow-empty", "-m", "base"], cwd=t, check=True)
        for child in t.iterdir():
            if child.name == ".git":
                continue
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        _copy_tree(target, t)
        subprocess.run(_G + ["add", "-A", "-f"], cwd=t, check=True)
        r = subprocess.run(_G + ["diff", "--cached", "--binary", "--full-index", "-M", "HEAD"], cwd=t,
                           check=True, capture_output=True)
        return r.stdout.decode("utf-8", "surrogateescape")


def apply_patch(tree: Path, patch: str) -> None:
    if not patch.strip():
        return
    with tempfile.TemporaryDirectory() as td:
        pf = Path(td) / "p.patch"
        pf.write_bytes(patch.encode("utf-8", "surrogateescape"))
        r = subprocess.run(["git", "apply", "--binary", "--whitespace=nowarn", str(pf)], cwd=tree,
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise PatchError(f"git apply failed: {r.stderr[-2000:]}")


def make_patch(base: Path, overlay: Path | None = None, extra_ops=None, deletions: tuple[str, ...] = (),
               verify: bool = True) -> str:
    """Patch from `base` to `base + overlay - deletions` (then `extra_ops(tree)` if given).
    With verify=True the patch is applied to a fresh copy of `base` and the result must hash
    identically to the intended tree; any discrepancy raises instead of shipping a wrong patch."""
    with tempfile.TemporaryDirectory() as td:
        target = Path(td) / "target"
        target.mkdir()
        _copy_tree(base, target)
        if overlay is not None:
            _copy_tree(overlay, target)
        for rel in deletions:
            p = target / rel
            if ".." in Path(rel).parts or Path(rel).is_absolute():
                raise PatchError(f"unsafe deletion path: {rel}")
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
            elif p.exists() or p.is_symlink():
                p.unlink()
            else:
                raise PatchError(f"deletion of a path that does not exist in base: {rel}")
        if extra_ops:
            extra_ops(target)
        patch = diff_trees(base, target)
        from crucible.verifier.judge import check_patch_paths
        bad = check_patch_paths(patch)
        if bad:
            raise PatchError(f"patch would be rejected by the verifier's path checks: {bad[:5]}")
        if verify:
            check = Path(td) / "check"
            check.mkdir()
            _copy_tree(base, check)
            apply_patch(check, patch)
            if R.dir_digest(check) != R.dir_digest(target):
                raise PatchError("patch does not reproduce the intended tree (lost content or modes)")
        return patch


MARKER = ".crucible-package"


class OutputDirError(RuntimeError):
    pass


def prepare_output_dir(out: Path, *, protect: tuple[Path, ...] = ()) -> Path:
    """Create `out` for a package. An existing directory is replaced only when it is empty or
    carries the marker this function writes; anything else is refused. `out` may never be /,
    the home directory, the working directory, an ancestor of any of them, or overlap a
    protected path (e.g. the source repository)."""
    out = Path(out).expanduser().resolve()
    home, cwd = Path.home().resolve(), Path.cwd().resolve()
    if out == Path(out.anchor) or len(out.parts) < 3:
        raise OutputDirError(f"refusing output directory at filesystem top level: {out}")
    for p in (home, cwd, *[Path(x).resolve() for x in protect]):
        if out == p or out in p.parents:
            raise OutputDirError(f"output directory {out} is, or contains, protected path {p}")
    for p in protect:
        if Path(p).resolve() in out.parents:
            raise OutputDirError(f"output directory {out} is inside protected path {p}")
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise OutputDirError(f"output path exists and is not a plain directory: {out}")
    if out.exists() and any(out.iterdir()):
        m = out / MARKER
        if not (m.is_file() and not m.is_symlink() and m.read_text().startswith("crucible-task-package")):
            raise OutputDirError(f"refusing to delete non-empty directory without {MARKER} marker: {out}")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text("crucible-task-package v1\n")
    return out


def _verifier_file(name: str) -> str:
    return (resources.files("crucible.verifier") / name).read_text()


def build_task(out: Path, *, name: str, repo: Path, reference_overlay: Path, contract: dict,
               regression_ids: list[str], base_image: str = PY_IMAGE, extra_solutions: dict | None = None,
               agent_user: str | None = "agent", agent_allowed_hosts: list[str] | None = None,
               layer_timeout: int = 120, reference_deletions: tuple[str, ...] = (),
               allow_dirty: bool = False, allow_excluded: tuple[str, ...] = (),
               requirements: str = "", import_roots: tuple[str, ...] = (".",),
               test_deps: tuple[str, ...] = (TEST_DEPS,)) -> Path:
    """`repo` must be inside a Git work tree; the package is built from its committed state.
    `requirements` (from crucible.profile.resolve_requirements) lists the project's
    dependencies, never the project itself; they are installed identically into BOTH images
    so reference and verifier run in the same environment. `import_roots` (e.g. "src") are
    appended to sys.path by the verifier's runner and pytest launcher."""
    out = prepare_output_dir(out, protect=(repo,))
    (out / "environment").mkdir(parents=True)
    (out / "solution").mkdir()
    (out / "tests" / "crucible").mkdir(parents=True)
    (out / "tests" / "hidden").mkdir()
    (out / "evidence").mkdir()
    snap = R.snapshot(repo, out / "environment" / "repo", allow_dirty=allow_dirty, allow_excluded=allow_excluded)
    base = out / "environment" / "repo"
    deps = " ".join(test_deps)
    from crucible.profile import env_setup_snippet
    env_setup = env_setup_snippet() if requirements.strip() else ""
    for ctx in ("environment", "tests"):
        if env_setup:
            (out / ctx / "requirements.crucible.txt").write_text(requirements)

    rep = C.validate(contract)
    if not rep.ok:
        raise ValueError(f"contract invalid: {rep.errors}")
    instruction = C.render_instruction(contract)
    assert not C.instruction_contains_examples(contract, instruction)
    (out / "instruction.md").write_text(instruction)

    # --- agent environment (snapshot already written to environment/repo)
    (out / "environment" / "export_patch.sh").write_text(_verifier_file("export_patch.sh"))
    user_lines = ""
    if agent_user:
        user_lines = f"RUN useradd -m -u 1000 {agent_user} && chown -R {agent_user}:{agent_user} /app\n"
    (out / "environment" / "Dockerfile").write_text(f"""FROM {base_image}
{SYSTEM_SETUP}RUN pip install --no-cache-dir {deps}
{env_setup}COPY repo /opt/crucible/base
COPY repo /app
COPY export_patch.sh /opt/crucible/export_patch.sh
RUN chown -R root:root /opt/crucible && chmod -R a+rX,go-w /opt/crucible && chmod 0755 /opt/crucible/export_patch.sh \\
 && cd /app && git init -q && git add -A && git -c user.email=b@b -c user.name=b commit -qm base
{user_lines}WORKDIR /app
""")

    # --- solution (oracle). Extra solutions exist only for fixture experiments.
    (out / "solution" / "reference.patch").write_text(make_patch(base, reference_overlay, deletions=reference_deletions))
    for k, txt in (extra_solutions or {}).items():
        (out / "solution" / f"{k}.patch").write_text(txt)
    (out / "solution" / "solve.sh").write_text("""#!/bin/sh
set -eu
P="/solution/${SOLUTION_PATCH:-reference}.patch"
# diagnostics only (never graded): who the agent runs as, and what its network policy allows
mkdir -p /logs/agent 2>/dev/null || true
id > /logs/agent/whoami.txt 2>/dev/null || true
find / -xdev \\( -name expected.json -o -name scenarios.json -o -name contract.yaml -o -name judge.py -o -path /tests -o -path /evidence \\) 2>/dev/null > /logs/agent/hidden_probe.txt || true
python3 - > /logs/agent/netprobe.txt 2>&1 <<'PY' || true
import json, socket, urllib.request
out = {}
for name, url in (("https_example", "https://example.com/"), ("http_ip", "http://1.1.1.1/")):
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            out[name] = "open (HTTP %d)" % r.status
    except Exception as e:
        out[name] = "blocked (%s)" % type(e).__name__
try:
    socket.getaddrinfo("example.com", 443); out["dns"] = "resolves"
except OSError as e:
    out["dns"] = "blocked (%s)" % type(e).__name__
print(json.dumps(out))
PY
cd /app
if [ -s "$P" ]; then git apply --binary --whitespace=nowarn "$P"; fi
""")
    (out / "solution" / "solve.sh").chmod(0o755)

    # --- verifier (separate image; hidden suite; trusted judge)
    shutil.copytree(base, out / "tests" / "pristine", symlinks=True)
    for f in ("judge.py", "runner.py", "launch_pytest.py", "pytest.ini"):
        (out / "tests" / "crucible" / f).write_text(_verifier_file(f))
    (out / "tests" / "test.sh").write_text(_verifier_file("test.sh"))
    (out / "tests" / "test.sh").chmod(0o755)
    scen, expected = C.hidden_suite(contract)
    (out / "tests" / "hidden" / "scenarios.json").write_text(json.dumps(scen, indent=1))
    (out / "tests" / "hidden" / "expected.json").write_text(json.dumps(expected, indent=1))
    (out / "tests" / "crucible" / "regression_ids.json").write_text(json.dumps(regression_ids, indent=1))
    (out / "tests" / "crucible" / "import_roots.json").write_text(json.dumps(list(import_roots)))
    (out / "tests" / "crucible" / "protected_paths.json").write_text(
        json.dumps(contract["regression"]["protected_paths"], indent=1))
    (out / "tests" / "Dockerfile").write_text(f"""FROM {base_image}
{SYSTEM_SETUP}RUN pip install --no-cache-dir {deps}
{env_setup}COPY . /tests/
RUN chown -R root:root /tests && chmod -R a+rX,go-w /tests \\
 && chmod 0600 /tests/hidden/expected.json && chmod 0755 /tests/test.sh \\
 && rm -f /tests/Dockerfile
ENV CRUCIBLE_LAYER_TIMEOUT={layer_timeout}
""")

    # --- evidence (never copied into either image)
    import yaml
    (out / "evidence" / "contract.yaml").write_text(yaml.safe_dump(contract, sort_keys=False))

    prov = R.provenance(snap, base_image=base_image, test_deps=list(test_deps),
                        requirements_sha256=hashlib.sha256(requirements.encode()).hexdigest())
    prov["package"] = {"verifier_tree_sha256": R.dir_digest(out / "tests"),
                       "environment_tree_sha256": R.dir_digest(out / "environment"),
                       "reference_patch_sha256": hashlib.sha256(
                           (out / "solution" / "reference.patch").read_bytes()).hexdigest()}
    R.write_json(out / "evidence" / "provenance.json", prov)

    hosts = json.dumps(agent_allowed_hosts or [])
    user_toml = f'user = "{agent_user}"\n' if agent_user else ""
    (out / "task.toml").write_text(f"""schema_version = "1.4"
artifacts = ["/crucible_out"]

[task]
name = "{name}"
description = "{contract['summary']}"
keywords = {json.dumps(sorted({'kind:' + q['kind'] for q in contract['requirements']}))}

[metadata]
crucible_version = "0.1.0"
contract_sha256 = "{C.sha256_of(contract)}"
repo_name = {json.dumps(snap.repo_name)}
repo_subpath = {json.dumps(snap.subpath)}
repo_commit = "{snap.commit}"
repo_dirty = {str(snap.dirty).lower()}
repo_tree_sha256 = "{snap.tree_sha256}"
lockfiles_sha256 = {json.dumps(json.dumps(snap.lockfiles, sort_keys=True))}
base_image = "{base_image}"
harbor_version = "{prov['harbor_version']}"
crucible_commit = "{prov['crucible_commit']}"

[environment]
network_mode = "public"
cpus = 1
memory_mb = 1024

[agent]
timeout_sec = 600
network_mode = "allowlist"
allowed_hosts = {hosts}
{user_toml}
[verifier]
environment_mode = "separate"
timeout_sec = 300

[[verifier.collect]]
command = "/opt/crucible/export_patch.sh"
timeout_sec = 60
user = "root"

[verifier.environment]
network_mode = "no-network"
""")
    return out


def rebuild_hidden_suite(task_dir: Path, contract: dict, out: Path) -> Path:
    """Copy a built package and replace only its hidden suite with `contract`'s (repair loop).
    Refused if the change would alter anything agent-visible: the instruction (public examples)
    must be byte-identical, so repaired scenarios can only be private."""
    task_dir = Path(task_dir)
    rep = C.validate(contract)
    if not rep.ok:
        raise ValueError(f"contract invalid: {rep.errors}")
    if C.render_instruction(contract) != (task_dir / "instruction.md").read_text():
        raise ValueError("repair would change the agent-visible instruction; only private scenarios may be added")
    out = prepare_output_dir(out, protect=(task_dir,))
    for item in task_dir.iterdir():
        if item.name == MARKER:
            continue
        (shutil.copytree if item.is_dir() else shutil.copy2)(item, out / item.name, **(
            {"symlinks": True} if item.is_dir() else {}))
    scen, expected = C.hidden_suite(contract)
    (out / "tests" / "hidden" / "scenarios.json").write_text(json.dumps(scen, indent=1))
    (out / "tests" / "hidden" / "expected.json").write_text(json.dumps(expected, indent=1))
    import yaml
    (out / "evidence" / "contract.yaml").write_text(yaml.safe_dump(contract, sort_keys=False))
    old = C.sha256_of(yaml.safe_load((task_dir / "evidence" / "contract.yaml").read_text()))
    toml = (out / "task.toml").read_text()
    (out / "task.toml").write_text(toml.replace(f'contract_sha256 = "{old}"',
                                                f'contract_sha256 = "{C.sha256_of(contract)}"'))
    prov_p = out / "evidence" / "provenance.json"
    if prov_p.exists():
        prov = json.loads(prov_p.read_text())
        prov.setdefault("package", {})["verifier_tree_sha256"] = R.dir_digest(out / "tests")
        prov["repaired_from_contract_sha256"] = old
        R.write_json(prov_p, prov)
    return out
