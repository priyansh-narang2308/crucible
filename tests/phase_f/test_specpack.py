"""crucible.specpack: spec-format packaging, without Docker."""
import importlib.util
import json
import subprocess
import tarfile
import tomllib
from pathlib import Path

import pytest

from crucible import specpack as S

SHA = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def _repo(tmp_path):
    r = tmp_path / "repo"
    (r / "tests").mkdir(parents=True)
    (r / "tests/test_a.py").write_text("def test_a():\n    assert True\n")
    (r / "pyproject.toml").write_text("[project]\nname='x'\n")
    (r / "src").mkdir()
    return r


def _task(tmp_path, **kw):
    base = dict(task_id="t", repo="o/r", repo_url="https://example.invalid/r.git", base_commit=SHA, base_ref="1.0",
                license="BSD-3-Clause", instruction="# Do it\n",
                solution_patch="--- a/src/m.py\n+++ b/src/m.py\n@@ -0,0 +1 @@\n+x = 1\n",
                feature_tests={"tests/test_feat.py": "def test_f():\n    pass\n"},
                fail_to_pass=["tests/test_feat.py::test_f"], pass_to_pass=["tests/test_a.py::test_a"],
                requirements="pytest==9.0.2\n", pristine_root=_repo(tmp_path))
    base.update(kw)
    return S.SpecTask(**base)


def test_layout_and_toml(tmp_path):
    out = S.build(_task(tmp_path), tmp_path / "out")
    for f in ("instruction.md", "task.toml", "environment/Dockerfile", "environment/requirements.txt",
              "solution/solve.sh", "solution/solution.patch", "tests/test.sh", "tests/grade.py",
              "tests/crucible_outcomes.py", "tests/fail_to_pass.json", "tests/pass_to_pass.json",
              "tests/pristine_tests.tar.gz", "tests/feature/tests/test_feat.py"):
        assert (out / f).is_file(), f
    cfg = tomllib.loads((out / "task.toml").read_text())
    assert cfg["schema_version"] == "1.4"
    assert cfg["metadata"]["base_commit"] == SHA and cfg["metadata"]["license"] == "BSD-3-Clause"
    assert cfg["verifier"]["environment_mode"] == "shared"
    assert json.loads((out / "tests/fail_to_pass.json").read_text()) == ["tests/test_feat.py::test_f"]
    assert SHA in (out / "environment/Dockerfile").read_text()
    assert (out / "tests/test.sh").stat().st_mode & 0o111


def test_pristine_tar_is_deterministic_and_scoped(tmp_path):
    t = _task(tmp_path)
    a = S._deterministic_targz(t.pristine_root, t.restore_paths)
    b = S._deterministic_targz(t.pristine_root, t.restore_paths)
    assert a == b
    p = tmp_path / "p.tgz"
    p.write_bytes(a)
    with tarfile.open(p) as tar:
        assert sorted(tar.getnames()) == ["pyproject.toml", "tests/test_a.py"]


@pytest.mark.parametrize("kw,msg", [
    ({"base_commit": "abc123"}, "40-character"),
    ({"fail_to_pass": []}, "fail_to_pass is empty"),
    ({"pass_to_pass": ["tests/test_feat.py::test_f"]}, "both"),
    ({"fail_to_pass": ["tests/other.py::t"]}, "not in feature_tests"),
    ({"solution_patch": "--- a/tests/x.py\n+++ b/tests/x.py\n"}, "test infrastructure"),
    ({"feature_tests": {"../evil.py": ""}, "fail_to_pass": ["../evil.py::t"]}, "inside the repo"),
])
def test_check_rejects(tmp_path, kw, msg):
    with pytest.raises(S.SpecPackError, match=msg):
        S.build(_task(tmp_path, **kw), tmp_path / "out")


def _grade():
    spec = importlib.util.spec_from_file_location("grade", S.TESTS_DIR / "grade.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("outcomes,expected", [
    ({"f1": "passed", "f2": "passed", "p1": "passed"}, 1.0),
    ({"f1": "passed", "f2": "failed", "p1": "passed"}, 0.5),
    ({"f1": "passed", "f2": "passed", "p1": "failed"}, 0.0),   # any regression -> 0
    ({"f1": "passed", "f2": "passed"}, 0.0),                    # missing regression test -> 0
    ({"f1": "skipped", "f2": "collection_error", "p1": "passed"}, 0.0),
])
def test_reward_formula(outcomes, expected):
    assert _grade().compute(["f1", "f2"], ["p1"], outcomes)["reward"] == expected


def test_solve_sh_applies_patch(tmp_path):
    out = S.build(_task(tmp_path), tmp_path / "out")
    assert "git apply" in (out / "solution/solve.sh").read_text()
    assert subprocess.run(["bash", "-n", str(out / "tests/test.sh")]).returncode == 0
