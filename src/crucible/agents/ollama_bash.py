"""A minimal bash-loop coding agent for Harbor, driven by a local Ollama model ($0).

Each turn the model replies with exactly one ```bash block; it runs in the task
container (cwd /app) through Harbor's environment.exec and the output is sent back.
The model says DONE when finished. The agent process runs on the host and talks to
Ollama on localhost, so the task container needs no network.

Usage (the organisers' command, with a custom agent import path):
    PYTHONPATH=src harbor run -p <task> -a crucible.agents.ollama_bash:OllamaBashAgent \
        -m gemma4:e2b -k 1 -o <out> --no-delete -y

Limits: 50 steps, 25 minutes wall clock (the tasks allow 30), 120 s per command,
observations truncated to 6000 characters, the last 12 exchanges kept in context.
Sampling is fixed (temperature 0.2, seed 1) so a run can be repeated.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
import urllib.request
from pathlib import Path

from harbor.agents.base import BaseAgent
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

SYSTEM = """You are a software engineer working in a Linux container. The repository is at /app (Python).

You act by replying with exactly ONE bash code block per message:

```bash
<command>
```

It runs in /app and you then see its output. Rules:
- One code block per reply. Commands must be non-interactive.
- Read files with `grep -n` and `sed -n 'START,ENDp' FILE`; do not print whole large files.
- Edit files with a python3 heredoc script (`python3 - <<'EOF' ... EOF`) that does an exact
  string replacement, or with `cat > FILE <<'EOF'` for new files.
- Run tests with `python -m pytest -q -x -p no:cacheprovider tests/<file>.py`.
- Do not modify existing tests. You may add new test files.
- Change existing source files by editing them in place; never overwrite a whole existing file.
- When the task is fully implemented and checked, reply with the single word DONE and no code block."""

BLOCK = re.compile(r"```(?:bash|sh)?\s*\n(.*?)```", re.S)
MAX_STEPS = 50
WALL_SECONDS = 25 * 60
CMD_TIMEOUT = 120
OBS_CHARS = 6000
KEEP_EXCHANGES = 12


def truncate(text: str, n: int = OBS_CHARS) -> str:
    if len(text) <= n:
        return text
    half = n // 2
    return text[:half] + f"\n... [{len(text) - n} characters omitted] ...\n" + text[-half:]


class OllamaBashAgent(BaseAgent):
    @staticmethod
    def name() -> str:
        return "crucible-ollama-bash"

    def version(self) -> str:
        return "1.0.0"

    async def setup(self, environment: BaseEnvironment) -> None:
        pass

    def _chat(self, messages: list[dict]) -> dict:
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        body = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {"num_ctx": 16384, "temperature": 0.2, "seed": 1},
        }
        req = urllib.request.Request(f"{host}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read())

    def _context(self, history: list[dict]) -> list[dict]:
        head, rest = history[:2], history[2:]
        keep = rest[-2 * KEEP_EXCHANGES:]
        if len(keep) < len(rest):
            keep = [{"role": "user", "content": f"({(len(rest) - len(keep)) // 2} earlier steps omitted)"}] + keep
        return head + keep

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        t0 = time.time()
        # The same opening observation for every model: the repository layout. Also record
        # (for evidence) that the verifier's tests and the reference solution are not visible.
        layout = await environment.exec("git ls-files | grep -v '^docs/\\|^examples/\\|^\\.' | head -80",
                                        cwd="/app", timeout_sec=30)
        hidden = await environment.exec("ls -d /tests /solution 2>&1; true", timeout_sec=30)
        history = [{"role": "system", "content": SYSTEM},
                   {"role": "user", "content": f"Task:\n\n{instruction}\n\nRepository files (git ls-files, "
                                               f"docs and examples omitted):\n{layout.stdout or ''}"}]
        steps, n_in, n_out, stop = [], 0, 0, "max_steps"
        visibility = (hidden.stdout or "").strip()
        traj = Path(self.logs_dir) / "trajectory.json"

        def save() -> None:
            traj.write_text(json.dumps({"model": self.model_name, "stop": stop, "steps": steps,
                                        "tests_and_solution_visibility": visibility,
                                        "seconds": round(time.time() - t0, 1)}, indent=1))
            context.n_input_tokens, context.n_output_tokens, context.cost_usd = n_in, n_out, 0.0
            context.metadata = {"steps": len(steps), "stop": stop, "model": self.model_name}

        for i in range(MAX_STEPS):
            if time.time() - t0 > WALL_SECONDS:
                stop = "wall_clock"
                break
            r = await asyncio.to_thread(self._chat, self._context(history))
            reply = r["message"]["content"]
            n_in += r.get("prompt_eval_count", 0)
            n_out += r.get("eval_count", 0)
            history.append({"role": "assistant", "content": reply})
            m = BLOCK.search(reply)
            if not m:
                if "DONE" in reply:
                    stop = "done"
                    steps.append({"i": i, "reply": reply[:2000], "action": "DONE"})
                    save()
                    break
                obs = "Format error: reply with exactly one ```bash code block, or DONE."
                steps.append({"i": i, "reply": reply[:2000], "action": None, "obs": obs})
            else:
                cmd = m.group(1).strip()
                try:
                    res = await environment.exec(cmd, cwd="/app", timeout_sec=CMD_TIMEOUT)
                    out = (res.stdout or "") + (res.stderr or "")
                    obs = f"exit code {res.return_code}\n{truncate(out)}"
                except Exception as e:  # timeouts and exec errors are shown to the model
                    obs = f"command failed: {type(e).__name__}: {str(e)[:500]}"
                steps.append({"i": i, "cmd": cmd[:4000], "obs": obs[:3000]})
            history.append({"role": "user", "content": obs})
            save()
        save()
