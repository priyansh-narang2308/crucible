"""`harbor lint` as a mandatory packaging/certification gate.

We run every rule Harbor 0.26.0 ships (`--select ALL`) with `--json`. Any finding, any
non-zero exit, or unparseable output rejects the task. Lint success is static evidence only;
it says nothing about behavioural correctness."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from crucible.harborx import cli

# Rules listed by `harbor lint --help` in 0.26.0 (recorded so a Harbor upgrade that changes the
# set is noticed; ALL is what we select).
RULES_0_26 = ("invalid-task-config", "unknown-config-field", "invalid-task-files", "unused-harborignore",
              "root-agent", "shared-verifier", "overlapping-artifacts", "artifact-log-overlap",
              "compose-privileged", "compose-additional-capabilities", "compose-writable-bind-mount",
              "compose-external-bind-mount", "compose-symlink-bind-mount", "unpinned-image",
              "unpinned-python-dependency", "verifier-runtime-install", "verifier-network-download",
              "agent-image-test-leak")
SECURITY_RULES = {"root-agent", "shared-verifier", "compose-privileged", "compose-additional-capabilities",
                  "compose-writable-bind-mount", "compose-external-bind-mount", "compose-symlink-bind-mount",
                  "agent-image-test-leak", "verifier-network-download"}
REPRO_RULES = {"unpinned-image", "unpinned-python-dependency", "verifier-runtime-install"}


@dataclass
class LintResult:
    task_dir: str
    status: str                     # clean | findings | tool_error
    returncode: int
    findings: list = field(default_factory=list)
    by_class: dict = field(default_factory=dict)
    invocation: dict = field(default_factory=dict)
    json_path: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "clean"

    def to_dict(self):
        return asdict(self)


def classify(rule: str) -> str:
    if rule in SECURITY_RULES:
        return "security"
    if rule in REPRO_RULES:
        return "reproducibility"
    return "structure"


def lint(task_dir: Path, out_dir: Path, name: str = "lint") -> LintResult:
    inv = cli.run(["lint", "--select", "ALL", "--json", str(Path(task_dir).resolve())], log_dir=out_dir, name=name,
                  timeout=300)
    raw = Path(inv.stdout_path).read_text()
    jp = Path(out_dir) / f"{name}.json"
    try:
        findings = json.loads(raw) if raw.strip() else None
    except json.JSONDecodeError:
        findings = None
    if findings is None or not isinstance(findings, list):
        status = "tool_error"
        findings = []
    elif findings or inv.returncode != 0:
        status = "findings" if findings else "tool_error"
    else:
        status = "clean"
    jp.write_text(json.dumps(findings, indent=1))
    by: dict = {}
    for f in findings:
        rule = f.get("rule") or f.get("code") or f.get("name") or "unknown"
        by.setdefault(classify(rule), []).append(rule)
    return LintResult(str(task_dir), status, inv.returncode, findings, by, inv.to_dict(), str(jp))
