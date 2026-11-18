"""P0 regression tests: snapshot/provenance, make_patch completeness, output-dir safety, labels."""
import os
import subprocess
from pathlib import Path

import pytest

from crucible import repo as R
from crucible.judgerun import labels
from crucible.package import (MARKER, OutputDirError, PatchError, apply_patch, make_patch,
                              prepare_output_dir)


def _git_repo(d: Path, files: dict[str, bytes | str]) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    for rel, data in files.items():
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode())
    g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
    subprocess.run(g + ["init", "-q"], cwd=d, check=True)
    subprocess.run(g + ["add", "-A", "-f"], cwd=d, check=True)
    subprocess.run(g + ["commit", "-qm", "init"], cwd=d, check=True)
    return d


# ---------------------------------------------------------------- make_patch

@pytest.fixture
def base(tmp_path):
    b = tmp_path / "base"
    (b / "pkg").mkdir(parents=True)
    (b / "pkg" / "a.py").write_text("x = 1\n")
    (b / "pkg" / "old_name.py").write_text("def f():\n    return 'a fairly long body so rename detection works'\n" * 5)
    (b / "pkg" / "gone.py").write_text("y = 2\n")
    (b / "dir_to_remove").mkdir()
    (b / "dir_to_remove" / "z.txt").write_text("z\n")
    (b / "run.sh").write_text("#!/bin/sh\necho hi\n")
    (b / "run.sh").chmod(0o755)
    (b / "plain.sh").write_text("#!/bin/sh\n")
    (b / "img.bin").write_bytes(bytes(range(256)))
    (b / ".gitignore").write_text("*.log\ngenerated/\n")
    (b / "__pycache__").mkdir()
    (b / "__pycache__" / "junk.pyc").write_bytes(b"\0junk")
    return b


def _roundtrip(base: Path, patch: str, tmp_path: Path) -> Path:
    import shutil
    c = tmp_path / "check"
    shutil.copytree(base, c, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
    apply_patch(c, patch)
    return c


def test_patch_deletes_files_and_dirs(base, tmp_path):
    p = make_patch(base, deletions=("pkg/gone.py", "dir_to_remove"))
    assert "deleted file mode" in p
    c = _roundtrip(base, p, tmp_path)
    assert not (c / "pkg" / "gone.py").exists() and not (c / "dir_to_remove").exists()


def test_patch_rename_is_detected(base, tmp_path):
    def ops(t):
        (t / "pkg" / "old_name.py").rename(t / "pkg" / "new_name.py")
    p = make_patch(base, extra_ops=ops)
    assert "rename from pkg/old_name.py" in p and "rename to pkg/new_name.py" in p
    c = _roundtrip(base, p, tmp_path)
    assert (c / "pkg" / "new_name.py").exists() and not (c / "pkg" / "old_name.py").exists()


def test_patch_binary_and_exec_bits(base, tmp_path):
    def ops(t):
        (t / "img.bin").write_bytes(bytes(reversed(range(256))) + b"\0\xff")
        (t / "new.bin").write_bytes(b"\x89PNG\0\0\x01")
        (t / "run.sh").chmod(0o644)
        (t / "plain.sh").chmod(0o755)
    p = make_patch(base, extra_ops=ops)
    assert "GIT binary patch" in p
    assert "old mode 100755" in p and "new mode 100644" in p
    c = _roundtrip(base, p, tmp_path)
    assert (c / "img.bin").read_bytes().endswith(b"\0\xff")
    assert not os.access(c / "run.sh", os.X_OK) and os.access(c / "plain.sh", os.X_OK)


def test_patch_includes_gitignored_files(base, tmp_path):
    ov = tmp_path / "ov"
    (ov / "generated").mkdir(parents=True)
    (ov / "generated" / "table.py").write_text("T = {}\n")
    (ov / "notes.log").write_text("needed by the feature\n")
    p = make_patch(base, ov)
    c = _roundtrip(base, p, tmp_path)
    assert (c / "generated" / "table.py").exists() and (c / "notes.log").exists()


def test_patch_symlink_and_unicode_path(base, tmp_path):
    def ops(t):
        (t / "pkg" / "données_é.py").write_text("ok = 'é'\n")
        (t / "link_to_a").symlink_to("pkg/a.py")
    p = make_patch(base, extra_ops=ops)
    c = _roundtrip(base, p, tmp_path)
    assert (c / "pkg" / "données_é.py").read_text() == "ok = 'é'\n"
    assert (c / "link_to_a").is_symlink() and os.readlink(c / "link_to_a") == "pkg/a.py"


def test_patch_ignores_caches_and_refuses_bad_deletion(base):
    assert "__pycache__" not in make_patch(base, deletions=("pkg/gone.py",))
    with pytest.raises(PatchError):
        make_patch(base, deletions=("does/not/exist.py",))
    with pytest.raises(PatchError):
        make_patch(base, deletions=("../outside",))


def test_empty_change_gives_empty_patch(base):
    assert make_patch(base) == ""


# ---------------------------------------------------------------- snapshot / provenance

def test_snapshot_excludes_and_reports(tmp_path):
    pem = "-----BEGIN " + "RSA PRIVATE KEY-----"   # built at runtime so this file is not itself flagged
    key = pem + "\nMIIE\n-----END RSA PRIVATE KEY-----\n"
    repo = _git_repo(tmp_path / "r", {
        "src/app/__init__.py": "", "src/app/core.py": "V = 1\n", "uv.lock": "lock\n",
        ".env": "TOKEN=1\n", ".env.example": "TOKEN=\n", "deploy/id_rsa": key, "conf/key_material.txt": key,
        "src/app/__pycache__/core.cpython-312.pyc": b"\0", "build/lib/x.py": "x\n", "docs/build.md": "fine\n",
    })
    dest = tmp_path / "snap"
    s = R.snapshot(repo, dest)
    ex = {e["path"]: e["reason"] for e in s.excluded}
    assert ex[".env"] == "credential-filename"
    assert ex["deploy/id_rsa"] == "credential-filename"
    assert ex["conf/key_material.txt"] == "credential-content"
    assert ex["src/app/__pycache__/core.cpython-312.pyc"].startswith("cache")
    assert ex["build/lib/x.py"].startswith("build-artefact")
    assert (dest / ".env.example").exists() and (dest / "docs" / "build.md").exists()
    assert not (dest / ".env").exists() and not (dest / ".git").exists()
    assert len(s.commit) == 40 and not s.dirty
    assert s.tree_sha256 == R.dir_digest(dest)
    assert "uv.lock" in s.lockfiles


def test_snapshot_refuses_dirty_and_nonempty_dest(tmp_path):
    repo = _git_repo(tmp_path / "r", {"a.py": "a\n"})
    (repo / "a.py").write_text("changed\n")
    with pytest.raises(R.SnapshotError, match="uncommitted"):
        R.snapshot(repo, tmp_path / "s1")
    s = R.snapshot(repo, tmp_path / "s2", allow_dirty=True)
    assert s.dirty and (tmp_path / "s2" / "a.py").read_text() == "changed\n"
    (tmp_path / "s3").mkdir()
    (tmp_path / "s3" / "x").write_text("")
    subprocess.run(["git", "checkout", "-q", "a.py"], cwd=repo, check=True)
    with pytest.raises(R.SnapshotError, match="not empty"):
        R.snapshot(repo, tmp_path / "s3")


def test_snapshot_never_silently_drops_a_referenced_file(tmp_path):
    repo = _git_repo(tmp_path / "r", {"app.py": "open('service.pem').read()\n", "service.pem": "cert\n"})
    with pytest.raises(R.SnapshotError, match="referenced"):
        R.snapshot(repo, tmp_path / "s")
    s = R.snapshot(repo, tmp_path / "s2", allow_excluded=("service.pem",))
    assert (tmp_path / "s2" / "service.pem").exists() and not s.excluded


def test_snapshot_of_subdirectory_and_exec_bit(tmp_path):
    repo = _git_repo(tmp_path / "r", {"proj/tool.sh": "#!/bin/sh\n", "other/x.py": "x\n"})
    (repo / "proj" / "tool.sh").chmod(0o755)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qam", "x"], cwd=repo)
    s = R.snapshot(repo / "proj", tmp_path / "s")
    assert s.subpath == "proj" and (tmp_path / "s" / "tool.sh").exists()
    assert not (tmp_path / "s" / "other").exists()
    assert os.access(tmp_path / "s" / "tool.sh", os.X_OK)


def test_tree_digest_depends_on_path_mode_and_content(tmp_path):
    a = [("x/a.py", 0o100644, b"1")]
    assert R.tree_digest(a) != R.tree_digest([("y/a.py", 0o100644, b"1")])
    assert R.tree_digest(a) != R.tree_digest([("x/a.py", 0o100755, b"1")])
    assert R.tree_digest(a) != R.tree_digest([("x/a.py", 0o100644, b"2")])


# ---------------------------------------------------------------- output dir safety

def test_output_dir_refusals(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for bad in (Path("/"), Path.home(), tmp_path, tmp_path.parent):
        with pytest.raises(OutputDirError):
            prepare_output_dir(bad)
    repo = tmp_path / "repo"
    repo.mkdir()
    with pytest.raises(OutputDirError):
        prepare_output_dir(repo / "build", protect=(repo,))
    with pytest.raises(OutputDirError):
        prepare_output_dir(tmp_path, protect=(repo,))
    user = tmp_path / "users_stuff"
    user.mkdir()
    (user / "thesis.tex").write_text("precious")
    with pytest.raises(OutputDirError, match="marker"):
        prepare_output_dir(user)
    assert (user / "thesis.tex").read_text() == "precious"
    f = tmp_path / "afile"
    f.write_text("")
    with pytest.raises(OutputDirError):
        prepare_output_dir(f)


def test_output_dir_replaces_only_marked(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    out = prepare_output_dir(tmp_path / "pkg")
    assert (out / MARKER).exists()
    (out / "stale.txt").write_text("x")
    out = prepare_output_dir(tmp_path / "pkg")
    assert not (out / "stale.txt").exists() and (out / MARKER).exists()


# ---------------------------------------------------------------- labels

def test_fixture_label_only_on_fixtures():
    assert "crucible.fixture=1" in labels("fixture")
    assert "crucible.fixture=1" not in labels("production")
    assert "crucible.kind=production" in labels("production")
    with pytest.raises(ValueError):
        labels("whatever")
