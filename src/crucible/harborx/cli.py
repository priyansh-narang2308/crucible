"""Invoke the pinned Harbor CLI safely: argument arrays only (never a shell string), a scrubbed
environment, full stdout/stderr kept on disk, and a record of exactly what ran."""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from crucible.harborx import PINNED_HARBOR

# Provider credentials are removed from the environment Harbor sees unless a caller explicitly
# passes allow_credentials=True (only for an approved, budgeted live run).
_CRED = re.compile(r"(_API_KEY|_AUTH_TOKEN|_OAUTH_TOKEN|_SECRET|_ACCESS_KEY)$|^(ANTHROPIC|OPENAI|GEMINI|GOOGLE_API|"
                   r"OPENROUTER|AWS_SECRET|AZURE_OPENAI|CLAUDE_CODE)", re.I)
NON_BILLABLE_AGENTS = ("oracle", "nop")


class HarborError(RuntimeError):
    pass


def harbor_exe() -> Path:
    cand = Path(sys.executable).parent / "harbor"
    if cand.exists():
        return cand
    w = shutil.which("harbor")
    if not w:
        raise HarborError("harbor executable not found")
    return Path(w)


def harbor_version(exe: Path | None = None) -> str:
    r = subprocess.run([str(exe or harbor_exe()), "--version"], capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


def require_pinned(exe: Path | None = None) -> str:
    v = harbor_version(exe)
    if v != PINNED_HARBOR:
        raise HarborError(f"Harbor {v!r} found; Crucible is integrated against the pinned {PINNED_HARBOR}")
    return v


def scrubbed_env(allow_credentials: bool = False, extra: dict | None = None) -> tuple[dict, list[str]]:
    env = dict(os.environ)
    removed = []
    if not allow_credentials:
        for k in list(env):
            if _CRED.search(k):
                removed.append(k)
                env.pop(k)
    env["HARBOR_TELEMETRY"] = "off"
    env.setdefault("COLUMNS", "200")
    env.update(extra or {})
    return env, sorted(removed)


def _redact(argv: list[str]) -> list[str]:
    out = []
    for a in argv:
        if "=" in a and _CRED.search(a.split("=", 1)[0]):
            a = a.split("=", 1)[0] + "=<redacted>"
        out.append(a)
    return out


@dataclass
class Invocation:
    argv: list[str]
    cwd: str
    returncode: int
    seconds: float
    stdout_path: str
    stderr_path: str
    started_at: str
    scrubbed_env_keys: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def run(args: list[str], *, log_dir: Path, name: str, cwd: Path | None = None, timeout: int = 1800,
        allow_credentials: bool = False, exe: Path | None = None) -> Invocation:
    """Run `harbor <args...>`. `args` must be a list of separate arguments."""
    if isinstance(args, str) or not all(isinstance(a, str) for a in args):
        raise TypeError("Harbor arguments must be a list of strings (no shell strings)")
    exe = exe or harbor_exe()
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    env, removed = scrubbed_env(allow_credentials)
    argv = [str(exe), *args]
    t0 = time.monotonic()
    started = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
    try:
        r = subprocess.run(argv, cwd=str(cwd or log_dir), env=env, capture_output=True, text=True, timeout=timeout)
        rc, out, err = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        rc, out, err = 124, (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""), \
            f"crucible: harbor timed out after {timeout}s\n"
    so, se = log_dir / f"{name}.stdout.txt", log_dir / f"{name}.stderr.txt"
    so.write_text(out)
    se.write_text(err)
    inv = Invocation(argv=["harbor", *_redact(args)], cwd=str(cwd or log_dir), returncode=rc,
                     seconds=round(time.monotonic() - t0, 2), stdout_path=str(so), stderr_path=str(se),
                     started_at=started, scrubbed_env_keys=removed)
    (log_dir / f"{name}.invocation.json").write_text(json.dumps(inv.to_dict(), indent=1))
    return inv
