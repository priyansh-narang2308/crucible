"""Repository snapshot and provenance.

A task is built from an exact Git commit, never from whatever happens to be on disk:
  * the snapshot is taken from `git archive <commit>` (so .git and untracked junk never enter),
  * credentials, caches and build artefacts are excluded and every exclusion is reported,
  * an excluded file that kept files appear to reference is an error (never silently dropped),
  * the result is hashed (relative path + mode + content) and the hash goes into the package.
"""
from __future__ import annotations

import fnmatch
import hashlib
import io
import json
import re
import stat
import subprocess
import tarfile
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath

CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".nox", ".venv", "venv",
              "node_modules", ".eggs", ".hypothesis", ".ipynb_checkpoints", ".idea", ".vscode"}
ROOT_BUILD_DIRS = {"build", "dist", "htmlcov"}
SECRET_NAMES = [".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_dsa*", "id_ecdsa*",
                "id_ed25519*", ".netrc", ".pypirc", ".npmrc", "credentials*.json", "*.keystore", "*.jks"]
SECRET_ALLOW = {".env.example", ".env.sample", ".env.template", ".env.dist"}
SECRET_CONTENT = re.compile(rb"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----|AKIA[0-9A-Z]{16}"
                            rb"|ghp_[A-Za-z0-9]{36}|sk-ant-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}")
JUNK_SUFFIXES = (".pyc", ".pyo", ".coverage")
LOCKFILES = ["uv.lock", "poetry.lock", "Pipfile.lock", "pdm.lock", "pyproject.toml", "setup.cfg", "setup.py",
             "requirements*.txt", "requirements/*.txt", "constraints*.txt", "tox.ini", "pytest.ini"]
TEXT_SUFFIXES = {".py", ".toml", ".cfg", ".ini", ".txt", ".yaml", ".yml", ".json", ".md", ".rst", ".sh"}


class SnapshotError(RuntimeError):
    pass


@dataclass
class Snapshot:
    repo_name: str
    subpath: str
    commit: str
    dirty: bool
    tree_sha256: str
    n_files: int
    excluded: list[dict] = field(default_factory=list)
    lockfiles: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _git(cwd: Path, *args: str, binary: bool = False):
    r = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=cwd, capture_output=True,
                       text=not binary)
    if r.returncode != 0:
        raise SnapshotError(f"git {' '.join(args)} failed: {r.stderr if not binary else r.stderr.decode()}")
    return r.stdout


def exclusion_reason(rel: str, data: bytes | None) -> str | None:
    p = PurePosixPath(rel)
    parts = p.parts
    if ".git" in parts:
        return "vcs-metadata"
    for d in parts[:-1]:
        if d in CACHE_DIRS or d.endswith(".egg-info"):
            return f"cache-or-env-dir:{d}"
    if len(parts) > 1 and parts[0] in ROOT_BUILD_DIRS:
        return f"build-artefact-dir:{parts[0]}"
    name = p.name
    if name.endswith(JUNK_SUFFIXES):
        return "compiled-or-coverage"
    if name not in SECRET_ALLOW and any(fnmatch.fnmatch(name, pat) for pat in SECRET_NAMES):
        return "credential-filename"
    if data is not None and SECRET_CONTENT.search(data[:1_000_000]):
        return "credential-content"
    return None


def tree_digest(entries: list[tuple[str, int, bytes]]) -> str:
    h = hashlib.sha256()
    for rel, mode, data in sorted(entries):
        h.update(rel.encode() + b"\0" + oct(mode).encode() + b"\0" + hashlib.sha256(data).hexdigest().encode() + b"\n")
    return h.hexdigest()


def dir_entries(root: Path) -> list[tuple[str, int, bytes]]:
    out = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if ".git" in PurePosixPath(rel).parts:
            continue
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode):
            out.append((rel, 0o120000, str(p.readlink()).encode()))
        elif stat.S_ISREG(st.st_mode):
            out.append((rel, 0o100755 if st.st_mode & 0o111 else 0o100644, p.read_bytes()))
    return out


def dir_digest(root: Path) -> str:
    return tree_digest(dir_entries(root))


def _referenced(excluded: list[str], kept_text: str) -> list[str]:
    hits = []
    for rel in excluded:
        name = PurePosixPath(rel).name
        stem = PurePosixPath(rel).stem
        if rel in kept_text or (len(name) > 4 and re.search(r"[\"'/ ]" + re.escape(name) + r"[\"' \n)]", kept_text)):
            hits.append(rel)
        elif name.endswith(".py") and re.search(rf"\b(import|from)\s+[\w.]*\b{re.escape(stem)}\b", kept_text):
            hits.append(rel)
    return hits


def snapshot(repo: Path, dest: Path, *, allow_dirty: bool = False, allow_excluded: tuple[str, ...] = ()) -> Snapshot:
    """Copy the committed state of `repo` (a Git work tree or a subdirectory of one) into `dest`."""
    repo = repo.resolve()
    top = Path(_git(repo, "rev-parse", "--show-toplevel").strip())
    prefix = _git(repo, "rev-parse", "--show-prefix").strip()
    commit = _git(repo, "rev-parse", "HEAD").strip()
    status = _git(repo, "status", "--porcelain", "--untracked-files=all", "--", ".")
    dirty = bool(status.strip())
    if dirty and not allow_dirty:
        raise SnapshotError("repository has uncommitted changes under the snapshot path; commit them "
                            f"or pass allow_dirty (first lines: {status.splitlines()[:5]})")
    entries: list[tuple[str, int, bytes]] = []
    if not dirty:
        raw = _git(top, "archive", "--format=tar", commit, "--", prefix or ".", binary=True)
        with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
            for m in tf.getmembers():
                name = m.name[len(prefix):] if prefix and m.name.startswith(prefix) else m.name
                if not name or m.isdir() or name.startswith("pax_global_header"):
                    continue
                if m.issym():
                    entries.append((name, 0o120000, m.linkname.encode()))
                elif m.isfile():
                    entries.append((name, 0o100755 if m.mode & 0o111 else 0o100644, tf.extractfile(m).read()))
                else:
                    raise SnapshotError(f"unsupported tar member type for {name}")
        if _git(top, "ls-tree", "-r", commit, "--", prefix or ".").count(" commit ") > 0:
            raise SnapshotError("repository contains Git submodules; not supported")
    else:
        files = _git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
        for rel in filter(None, files):
            p = repo / rel
            if p.is_symlink():
                entries.append((rel, 0o120000, str(p.readlink()).encode()))
            elif p.is_file():
                entries.append((rel, 0o100755 if p.stat().st_mode & 0o111 else 0o100644, p.read_bytes()))
    kept, excluded = [], []
    for rel, mode, data in entries:
        if PurePosixPath(rel).is_absolute() or ".." in PurePosixPath(rel).parts:
            raise SnapshotError(f"unsafe path in repository: {rel}")
        why = exclusion_reason(rel, None if mode == 0o120000 else data)
        if why and rel not in allow_excluded:
            excluded.append({"path": rel, "reason": why})
        else:
            kept.append((rel, mode, data))
    kept_text = "\n".join(d.decode("utf-8", "replace") for r, m, d in kept
                          if PurePosixPath(r).suffix in TEXT_SUFFIXES and len(d) < 2_000_000)
    needed = _referenced([e["path"] for e in excluded if not e["reason"].startswith("cache")
                          and e["reason"] != "compiled-or-coverage"], kept_text)
    if needed:
        raise SnapshotError(f"excluded files appear to be referenced by kept files: {needed}; "
                            "pass them in allow_excluded if they are required (credentials never are)")
    if dest.exists() and any(dest.iterdir()):
        raise SnapshotError(f"snapshot destination is not empty: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    for rel, mode, data in kept:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if mode == 0o120000:
            target.symlink_to(data.decode())
        else:
            target.write_bytes(data)
            target.chmod(0o755 if mode == 0o100755 else 0o644)
    lock = {}
    for rel, mode, data in kept:
        if any(fnmatch.fnmatch(rel, pat) for pat in LOCKFILES):
            lock[rel] = hashlib.sha256(data).hexdigest()
    return Snapshot(repo_name=top.name, subpath=prefix.rstrip("/"), commit=commit, dirty=dirty,
                    tree_sha256=tree_digest(kept), n_files=len(kept), excluded=excluded, lockfiles=lock)


def harbor_version() -> str:
    try:
        from importlib.metadata import version
        return version("harbor")
    except Exception:  # noqa: BLE001
        return "unknown"


def crucible_commit() -> str:
    try:
        here = Path(__file__).resolve().parent
        c = _git(here, "rev-parse", "HEAD").strip()
        dirty = bool(_git(here, "status", "--porcelain", "--", ".").strip())
        return c + ("+dirty" if dirty else "")
    except SnapshotError:
        return "unknown"


def provenance(snap: Snapshot, *, base_image: str, test_deps: list[str], requirements_sha256: str | None) -> dict:
    return {
        "repository": snap.to_dict(),
        "environment": {"base_image": base_image, "test_deps": test_deps,
                        "requirements_sha256": requirements_sha256},
        "harbor_version": harbor_version(),
        "crucible_commit": crucible_commit(),
    }


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=1, sort_keys=True) + "\n")
