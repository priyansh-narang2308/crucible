"""Repository intake (Phase E preparation): a read-only compatibility report for an
unfamiliar repository, produced before anything is built, run or generated.

Never executes repository code, never touches the network and never writes inside the
repository. Each checklist item is PASS, WARN (works, but a human must look) or BLOCK
(the current pipeline cannot handle it). The next steps (Docker baseline, intel,
discovery) are listed rather than run, because they execute repository code.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from crucible import profile as P

SCHEMA = "crucible-intake/1"
PASS, WARN, BLOCK = "PASS", "WARN", "BLOCK"
SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", ".tox", ".mypy_cache", "build", "dist",
        ".pytest_cache", ".eggs"}
LANG = {".py": "Python", ".js": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".go": "Go",
        ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".rb": "Ruby", ".php": "PHP", ".cs": "C#",
        ".c": "C", ".h": "C", ".cpp": "C++", ".hpp": "C++", ".pyx": "Cython", ".swift": "Swift"}
LICENCES = [  # (SPDX id, distinctive phrase)
    ("MIT", "permission is hereby granted, free of charge"),
    ("Apache-2.0", "apache license"),
    ("BSD-3-Clause", "neither the name of"),
    ("BSD-2-Clause", "redistributions in binary form must reproduce"),
    ("GPL-3.0", "gnu general public license"),
    ("LGPL", "gnu lesser general public license"),
    ("AGPL-3.0", "gnu affero general public license"),
    ("MPL-2.0", "mozilla public license"),
    ("ISC", "permission to use, copy, modify, and/or distribute"),
    ("Unlicense", "this is free and unencumbered software"),
]
SECRET = re.compile(r"(sk-ant-[A-Za-z0-9_-]{8,}|sk-[A-Za-z0-9]{32,}|ghp_[A-Za-z0-9]{36}|AKIA[0-9A-Z]{16}|"
                    r"-----BEGIN [A-Z ]*PRIVATE KEY-----)")
NETWORK_HINTS = re.compile(r"\b(requests\.(get|post)|urllib\.request|httpx\.|aiohttp|socket\.connect|boto3)\b")
DB_HINTS = re.compile(r"\b(psycopg2?|pymysql|redis\.Redis|pymongo|sqlalchemy\.create_engine\(['\"](postgres|mysql))")


def _files(root: Path):
    for p in root.rglob("*"):
        if p.is_file() and not any(x in SKIP for x in p.relative_to(root).parts):
            yield p


def _git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=20)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def _licence(root: Path) -> dict:
    cands = [p for p in root.iterdir() if p.is_file() and re.match(r"(licen[cs]e|copying)", p.name, re.I)]
    if not cands:
        return {"file": None, "spdx_guess": None}
    text = cands[0].read_text(errors="replace").lower()
    guess = next((sid for sid, phrase in LICENCES if phrase in text), "UNRECOGNISED")
    return {"file": cands[0].name, "spdx_guess": guess,
            "sha256": hashlib.sha256(cands[0].read_bytes()).hexdigest()}


def inspect(root: Path) -> dict:
    root = Path(root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(root)
    items: list[dict] = []

    def item(area, check, status, detail):
        items.append({"area": area, "check": check, "status": status, "detail": detail})

    files = list(_files(root))
    langs = Counter(LANG[p.suffix] for p in files if p.suffix in LANG)
    loc = {lang: 0 for lang in langs}
    for p in files:
        if p.suffix in LANG:
            try:
                loc[LANG[p.suffix]] += sum(1 for _ in p.open(errors="replace"))
            except OSError:
                pass
    primary = langs.most_common(1)[0][0] if langs else None
    big = [p.relative_to(root).as_posix() for p in files if p.stat().st_size > 5_000_000]

    # provenance
    top = _git(root, "rev-parse", "--show-toplevel")
    own = top is not None and Path(top).resolve() == root  # not a subfolder of some other checkout
    commit = _git(root, "rev-parse", "HEAD") if own else None
    dirty = _git(root, "status", "--porcelain") if own else None
    remote = _git(root, "remote", "get-url", "origin") if own else None
    item("provenance", "git repository with a commit", PASS if commit else WARN,
         commit or "not a git checkout: provenance is a tree hash only")
    item("provenance", "clean working tree", PASS if commit and not dirty else WARN,
         "clean" if commit and not dirty else "uncommitted changes or no git; snapshot with --allow-dirty and record it")

    # licence
    lic = _licence(root)
    item("licence", "licence file present", PASS if lic["file"] else BLOCK,
         lic["file"] or "no LICENSE/COPYING file: do not redistribute until the organisers confirm terms")
    if lic["file"]:
        copyleft = lic["spdx_guess"] in ("GPL-3.0", "AGPL-3.0", "LGPL")
        item("licence", "licence identified", WARN if copyleft or lic["spdx_guess"] == "UNRECOGNISED" else PASS,
             f"{lic['spdx_guess']}" + (" (copyleft: confirm packaging terms)" if copyleft else ""))

    # language
    item("language", "primary language supported (Python)", PASS if primary == "Python" else BLOCK,
         f"primary={primary}; census={dict(langs)}" +
         ("" if primary == "Python" else " — verifier, intel and twins are Python-only today"))
    mixed = {k: v for k, v in langs.items() if k not in ("Python", "Cython")}
    if primary == "Python" and mixed:
        item("language", "secondary languages", WARN, f"{mixed}: ignored by intel; check they are not core logic")

    # python profile
    prof = None
    if primary == "Python":
        try:
            prof = P.profile_static(root)
        except Exception as e:  # noqa: BLE001 - report, never crash intake
            item("dependencies", "static profile", BLOCK, f"{type(e).__name__}: {e}")
    if prof:
        item("dependencies", "dependency manager", PASS if prof.dependency_manager != "none" else WARN,
             f"{prof.dependency_manager}; lockfiles={prof.lockfiles}")
        pinned = bool(prof.lockfiles)
        item("dependencies", "reproducible pins", PASS if pinned or not prof.dependencies else WARN,
             f"{len(prof.dependencies)} runtime deps" + ("" if pinned else "; no lock file: pin before the baseline"))
        item("dependencies", "python version", PASS, prof.requires_python or "unspecified (image default 3.12)")
        item("tests", "test framework", PASS if prof.test_framework == "pytest" else
             (WARN if prof.test_framework in ("unittest",) else BLOCK), prof.test_framework)
        item("tests", "tests discovered", PASS if prof.test_paths else BLOCK,
             f"paths={prof.test_paths}; command={prof.test_command}")
        if prof.pytest_plugins_required:
            item("tests", "pytest plugins", WARN, f"{prof.pytest_plugins_required}: must be installable offline")
        item("structure", "import roots", PASS if prof.import_roots else WARN, prof.import_roots)
        for w in prof.warnings:
            item("structure", "profiler warning", WARN, w)

    # environment
    srcs = [p for p in files if p.suffix == ".py"]
    net = sorted({p.relative_to(root).as_posix() for p in srcs if NETWORK_HINTS.search(p.read_text(errors="replace"))})
    db = sorted({p.relative_to(root).as_posix() for p in srcs if DB_HINTS.search(p.read_text(errors="replace"))})
    item("environment", "no network in source", PASS if not net else WARN,
         net[:8] or "none found (verifier and baseline run offline)")
    item("environment", "no external services", PASS if not db else WARN,
         db[:8] or "none found (no Postgres/MySQL/Redis/Mongo clients)")
    item("environment", "container files", PASS,
         [n for n in ("Dockerfile", "docker-compose.yml", "compose.yaml", "tox.ini", "noxfile.py", "Makefile")
          if (root / n).exists()] or "none")
    item("environment", "large files (>5 MB)", PASS if not big else WARN, big[:8] or "none")

    # hygiene
    hits = sorted({p.relative_to(root).as_posix() for p in files
                   if p.stat().st_size < 2_000_000 and SECRET.search(p.read_text(errors="replace"))})
    item("security", "no committed secrets", PASS if not hits else BLOCK,
         hits[:8] or "none matched (heuristic regex)")

    # harbor interface (things only the organisers' spec can settle)
    item("harbor", "organiser task-interface spec", WARN,
         "manual: compare its task.toml/schema, reward format and submission layout with harborx (Harbor 0.26.0, schema 1.4)")

    status = BLOCK if any(i["status"] == BLOCK for i in items) else (WARN if any(i["status"] == WARN for i in items) else PASS)
    return {
        "schema": SCHEMA, "root": root.name, "verdict": status,
        "git": {"commit": commit, "dirty": bool(dirty), "remote": remote},
        "licence": lic,
        "size": {"files": len(files), "loc_by_language": loc},
        "profile": prof.to_dict() if prof else None,
        "checklist": items,
        "next_steps": [
            "crucible profile <repo> --baseline --runs 3   # Docker, offline: stable/flaky/failing tests",
            "scripts/run_phase_d.py discover --repo <repo>  # intel + 3–5 scored candidates",
            "human approval of one candidate (recorded, hash-chained)",
            "contract -> reference -> twins -> scripts/run_phase_d.py factory",
        ],
    }


def to_markdown(r: dict) -> str:
    out = [f"# Intake report: {r['root']}", "", f"**Verdict: {r['verdict']}**  ",
           f"commit `{r['git']['commit']}` dirty={r['git']['dirty']}  ",
           f"licence: {r['licence'].get('spdx_guess')} ({r['licence'].get('file')})  ",
           f"files: {r['size']['files']}, LOC: {r['size']['loc_by_language']}", "",
           "| Area | Check | Status | Detail |", "|---|---|---|---|"]
    for i in r["checklist"]:
        d = i["detail"] if isinstance(i["detail"], str) else json.dumps(i["detail"])
        out.append(f"| {i['area']} | {i['check']} | {i['status']} | {d.replace('|', '/')} |")
    out += ["", "## Next steps (these execute repository code; run only after review)", ""]
    out += [f"1. `{s}`" for s in r["next_steps"]]
    return "\n".join(out) + "\n"
