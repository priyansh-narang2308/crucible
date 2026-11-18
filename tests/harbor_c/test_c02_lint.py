"""C2 `harbor lint --select ALL --json` is a mandatory gate (real harbor executable)."""
import re
import shutil

import pytest

from _hc import WORK, pytestmark  # noqa: F401
from crucible.harborx import factory
from crucible.harborx import lint as LINT


def test_generated_task_lints_clean(built):
    assert built["manifest"]["lint"]["status"] == "clean" and built["manifest"]["lint"]["findings"] == []


@pytest.mark.parametrize("edit,rule", [
    (lambda t: (t / "environment" / "Dockerfile").write_text(
        re.sub(r"^FROM .*$", "FROM python:3.12-slim", (t / "environment" / "Dockerfile").read_text(), count=1,
               flags=re.M)), "unpinned-image"),
    (lambda t: (t / "task.toml").write_text((t /
     "task.toml").read_text().replace('user = "agent"\n', "")), "root-agent"),
    (lambda t: (t / "task.toml").write_text((t / "task.toml").read_text() +
     "bogus = 1\n"), "unknown-config-field"),
    (lambda t: (t / "tests" / "Dockerfile").write_text(
        (t / "tests" / "Dockerfile").read_text().replace("pytest==8.3.3", "pytest")), "unpinned-python-dependency"),
])
def test_lint_findings_reject_task(built, edit, rule):
    bad = WORK / "lint-neg" / rule
    if bad.exists():
        shutil.rmtree(bad)
    shutil.copytree(built["task"], bad)
    edit(bad)
    r = LINT.lint(bad, WORK / "lint", name=f"neg-{rule}")
    assert r.status == "findings" and not r.ok and r.returncode != 0
    assert rule in [f["rule"] for f in r.findings]
    from crucible.harborx import gates
    assert gates.lint_gate(r.to_dict()).status == "FAIL"


def test_factory_refuses_task_with_findings(monkeypatch, built):
    real = LINT.lint

    # lint a deliberately broken copy instead
    def lint_bad(task, out_dir, name="lint"):
        bad = WORK / "lint-neg" / "factory"
        if bad.exists():
            shutil.rmtree(bad)
        shutil.copytree(task, bad)
        (bad / "task.toml").write_text((bad / "task.toml").read_text() + "bogus = 1\n")
        return real(bad, out_dir, name)
    monkeypatch.setattr(LINT, "lint", lint_bad)
    import run_phase_c_harbor as R
    with pytest.raises(factory.TaskRejected, match="lint rejected"):
        R.build_depquota(WORK / "factory-neg", "neg")


def test_lint_success_is_not_behavioural_evidence(built):
    from crucible.harborx import gates
    ev = {"task_dir": str(built["task"]), "lint": built["manifest"]["lint"]}
    g = {x.name: x.status for x in gates.all_gates(ev)}
    assert g["harbor_lint"] == "PASS" and g["harbor_oracle_success"] == "NOT_RUN" and g["harbor_nop_rejection"] == "NOT_RUN"
