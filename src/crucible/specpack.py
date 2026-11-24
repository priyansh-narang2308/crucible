"""Spec-format task packages for the Innodata Track 1 interface (Harbor 0.25.x, schema 1.4).

Layout written by `build`:

    instruction.md                  the only file the agent sees
    task.toml                       schema 1.4; [metadata] carries repo, base_commit (40 hex), licence
    environment/Dockerfile          the repository fetched at base_commit, installed editable
    environment/requirements.txt    the repository's own pinned test dependencies (from uv.lock)
    solution/solve.sh               applies solution/solution.patch with `git apply`
    solution/solution.patch         the reference implementation
    tests/test.sh                   restores the base test tree, adds the feature tests, runs grade.py
    tests/grade.py                  the reward formula (below)
    tests/crucible_outcomes.py      pytest plugin recording one outcome per node id
    tests/fail_to_pass.json         feature tests (must fail at base, pass with the reference)
    tests/pass_to_pass.json         existing tests that pass at base in this very image (3 runs)
    tests/pristine_tests.tar.gz     the repository's test tree and pytest config at base_commit
    tests/feature/...               the feature test files, at their in-repository paths

Reward (as the organisers define it): 0.0 if any pass_to_pass test does not pass; otherwise
the fraction of fail_to_pass tests that pass. If pytest cannot run at all, no reward is
written, so Harbor reports an error (null) rather than a misleading score.

Everything runs with the repository's own pytest configuration and test runner.
"""
from __future__ import annotations

import gzip
import io
import json
import re
import tarfile
from dataclasses import dataclass, field
from pathlib import Path

from crucible.package import PY_IMAGE

SCHEMA = "crucible-specpack/1"
SHA = re.compile(r"^[0-9a-f]{40}$")
TESTS_DIR = Path(__file__).parent / "specpack_files"


class SpecPackError(ValueError):
    pass


@dataclass
class SpecTask:
    task_id: str
    repo: str                      # "pallets/click"
    repo_url: str                  # "https://github.com/pallets/click.git"
    base_commit: str               # full 40-character sha
    base_ref: str                  # e.g. "8.5.1"
    license: str                   # SPDX id
    instruction: str
    solution_patch: str
    feature_tests: dict[str, str]  # in-repo path -> content
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    requirements: str
    pristine_root: Path            # checkout of the repo at base_commit (for pristine_tests.tar.gz)
    restore_paths: tuple[str, ...] = ("tests", "pyproject.toml")
    python_image: str = PY_IMAGE
    agent_timeout_sec: float = 1800.0
    verifier_timeout_sec: float = 900.0
    metadata: dict = field(default_factory=dict)

    def check(self) -> None:
        errs = []
        if not SHA.match(self.base_commit):
            errs.append("base_commit must be a full 40-character lowercase sha")
        if not self.fail_to_pass:
            errs.append("fail_to_pass is empty")
        if not self.pass_to_pass:
            errs.append("pass_to_pass is empty")
        if set(self.fail_to_pass) & set(self.pass_to_pass):
            errs.append("a test is in both fail_to_pass and pass_to_pass")
        if len(set(self.fail_to_pass)) != len(self.fail_to_pass):
            errs.append("duplicate fail_to_pass ids")
        for p in self.feature_tests:
            if p.startswith("/") or ".." in Path(p).parts:
                errs.append(f"feature test path must be relative and inside the repo: {p}")
        files = {t.split("::")[0] for t in self.fail_to_pass}
        if not files <= set(self.feature_tests):
            errs.append(f"fail_to_pass ids refer to files not in feature_tests: {sorted(files - set(self.feature_tests))}")
        if not self.solution_patch.strip():
            errs.append("solution patch is empty")
        if re.search(r"^\+\+\+ b/(tests/|pyproject\.toml)", self.solution_patch, re.M):
            errs.append("solution patch touches test infrastructure that the verifier restores")
        if errs:
            raise SpecPackError("; ".join(errs))


def _toml_str(s: str) -> str:
    return json.dumps(s)  # a JSON string is a valid TOML basic string


def _deterministic_targz(root: Path, members: tuple[str, ...]) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz, tarfile.open(fileobj=gz, mode="w") as tar:
        paths = []
        for m in members:
            p = root / m
            if p.is_dir():
                paths += sorted(q for q in p.rglob("*") if "__pycache__" not in q.parts and q.is_file())
            elif p.is_file():
                paths.append(p)
        for p in paths:
            info = tarfile.TarInfo(p.relative_to(root).as_posix())
            data = p.read_bytes()
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def dockerfile(t: SpecTask) -> str:
    return (
        f"FROM {t.python_image}\n"
        "RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates less "
        "&& rm -rf /var/lib/apt/lists/*\n"
        f"# {t.repo} at {t.base_ref} = {t.base_commit}; history and remote are not kept\n"
        "WORKDIR /app\n"
        f"RUN git init -q /app && git -C /app fetch -q --depth 1 {t.repo_url} {t.base_commit} "
        "&& git -C /app checkout -q --detach FETCH_HEAD "
        f"&& test \"$(git -C /app rev-parse HEAD)\" = \"{t.base_commit}\"\n"
        "COPY requirements.txt /opt/task/requirements.txt\n"
        "RUN pip install --no-cache-dir -r /opt/task/requirements.txt && pip install --no-cache-dir --no-deps -e /app\n"
        "ENV PYTHONDONTWRITEBYTECODE=1\n"
    )


def task_toml(t: SpecTask) -> str:
    meta = {"repo": t.repo, "repo_url": t.repo_url, "base_commit": t.base_commit, "base_ref": t.base_ref,
            "license": t.license, "task_kind": "feature", "generator": "crucible", "generator_schema": SCHEMA,
            "fail_to_pass_count": len(t.fail_to_pass), "pass_to_pass_count": len(t.pass_to_pass),
            **t.metadata}
    lines = ['schema_version = "1.4"', "artifacts = []", "", "[metadata]"]
    for k, v in meta.items():
        lines.append(f"{k} = {json.dumps(v) if not isinstance(v, str) else _toml_str(v)}")
    lines += ["", "[verifier]", f"timeout_sec = {t.verifier_timeout_sec}", 'environment_mode = "shared"',
              "collect = []", "", "[agent]", f"timeout_sec = {t.agent_timeout_sec}", "",
              "[environment]", 'network_mode = "public"', "build_timeout_sec = 1200.0", 'os = "linux"',
              "mcp_servers = []", ""]
    return "\n".join(lines)


def test_sh(t: SpecTask) -> str:
    restore = " ".join(t.restore_paths)
    return (
        "#!/bin/bash\n"
        "# Verifier: restore the base test tree, add the hidden feature tests, grade.\n"
        "set -uo pipefail\n"
        "mkdir -p /logs/verifier\n"
        "cd /app || exit 3\n"
        f"rm -rf {restore}\n"
        "# untracked pytest configuration the agent may have added is removed too\n"
        "rm -f conftest.py pytest.ini tox.ini setup.cfg .pytest.ini\n"
        "tar -xzf /tests/pristine_tests.tar.gz -C /app || exit 3\n"
        "cp -R /tests/feature/. /app/ || exit 3\n"
        "exec python /tests/grade.py\n"
    )


def build(t: SpecTask, out: Path) -> Path:
    t.check()
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise SpecPackError(f"{out} exists and is not empty")
    for d in ("environment", "solution", "tests/feature"):
        (out / d).mkdir(parents=True, exist_ok=True)
    (out / "instruction.md").write_text(t.instruction.rstrip() + "\n")
    (out / "task.toml").write_text(task_toml(t))
    (out / "environment/Dockerfile").write_text(dockerfile(t))
    (out / "environment/requirements.txt").write_text(t.requirements)
    (out / "solution/solution.patch").write_text(t.solution_patch if t.solution_patch.endswith("\n")
                                                 else t.solution_patch + "\n")
    (out / "solution/solve.sh").write_text("#!/bin/bash\nset -euo pipefail\ncd /app\n"
                                           "git apply --whitespace=nowarn /solution/solution.patch\n")
    (out / "tests/test.sh").write_text(test_sh(t))
    for name in ("grade.py", "crucible_outcomes.py"):
        (out / "tests" / name).write_text((TESTS_DIR / name).read_text())
    (out / "tests/fail_to_pass.json").write_text(json.dumps(t.fail_to_pass, indent=1) + "\n")
    (out / "tests/pass_to_pass.json").write_text(json.dumps(t.pass_to_pass, indent=1) + "\n")
    (out / "tests/pristine_tests.tar.gz").write_bytes(_deterministic_targz(Path(t.pristine_root), t.restore_paths))
    for rel, body in t.feature_tests.items():
        p = out / "tests/feature" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    for sh in ("solution/solve.sh", "tests/test.sh"):
        (out / sh).chmod(0o755)
    return out
