"""Phase E intake: read-only compatibility checks on synthetic throwaway repos."""
import subprocess
from pathlib import Path

from crucible import intake as IN

ROOT = Path(__file__).resolve().parents[2]
MIT = "Permission is hereby granted, free of charge, to any person obtaining a copy"


def _repo(tmp: Path, *, licence=MIT, extra=None) -> Path:
    r = tmp / "r"
    (r / "src" / "pkg").mkdir(parents=True)
    (r / "tests").mkdir()
    (r / "src" / "pkg" / "__init__.py").write_text("def f():\n    return 1\n")
    (r / "tests" / "test_f.py").write_text("from pkg import f\n\ndef test_f():\n    assert f() == 1\n")
    (r / "pyproject.toml").write_text('[project]\nname="pkg"\nversion="0.1"\ndependencies=[]\n'
                                      '[tool.pytest.ini_options]\ntestpaths=["tests"]\npythonpath=["src"]\n')
    if licence:
        (r / "LICENSE").write_text(licence)
    for k, v in (extra or {}).items():
        (r / k).parent.mkdir(parents=True, exist_ok=True)
        (r / k).write_text(v)
    return r


def _status(rep, check):
    return next(i["status"] for i in rep["checklist"] if i["check"] == check)


def test_clean_python_repo_has_no_blocks(tmp_path):
    r = _repo(tmp_path)
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], check=True)
    rep = IN.inspect(r)
    assert rep["verdict"] != "BLOCK"
    assert rep["licence"]["spdx_guess"] == "MIT"
    assert rep["git"]["commit"] and not rep["git"]["dirty"]
    assert _status(rep, "tests discovered") == "PASS"


def test_missing_licence_blocks(tmp_path):
    rep = IN.inspect(_repo(tmp_path, licence=None))
    assert rep["verdict"] == "BLOCK" and _status(rep, "licence file present") == "BLOCK"


def test_non_python_blocks(tmp_path):
    r = tmp_path / "js"
    r.mkdir()
    (r / "LICENSE").write_text(MIT)
    (r / "index.js").write_text("module.exports = 1\n" * 50)
    rep = IN.inspect(r)
    assert _status(rep, "primary language supported (Python)") == "BLOCK"


def test_secret_blocks(tmp_path):
    rep = IN.inspect(_repo(tmp_path, extra={"src/pkg/cfg.py": 'KEY = "AKIA' + "A" * 16 + '"\n'}))
    assert _status(rep, "no committed secrets") == "BLOCK"


def test_network_and_db_warn(tmp_path):
    rep = IN.inspect(_repo(tmp_path, extra={"src/pkg/net.py": "import requests\nrequests.get('x')\nimport psycopg2\n"}))
    assert _status(rep, "no network in source") == "WARN"
    assert _status(rep, "no external services") == "WARN"


def test_subfolder_of_other_checkout_has_no_commit():
    rep = IN.inspect(ROOT / "fixtures" / "lendlib" / "repo")
    assert rep["git"]["commit"] is None


def test_intake_never_writes_into_repo(tmp_path):
    r = _repo(tmp_path)
    before = sorted(p.relative_to(r).as_posix() for p in r.rglob("*"))
    IN.inspect(r)
    assert sorted(p.relative_to(r).as_posix() for p in r.rglob("*")) == before
