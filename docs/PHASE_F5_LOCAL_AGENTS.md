# Phase F5: a local agent attempts the five click tasks

**Status: recorded, and stopped by choice.** Spend $0: a local Ollama model, no paid APIs, nothing
downloaded (Ollama and the model were already installed).

## Setup

* **Agent:** `crucible.agents.ollama_bash:OllamaBashAgent`, a minimal bash-loop agent in the style
  of mini-SWE-agent.
  * Each turn, the model replies with one ```bash block. The block runs in the task container
    (cwd `/app`) through Harbor's `environment.exec`. The model says DONE when it is finished.
  * The opening observation is the task instruction plus the repository file list.
  * Limits: 50 steps, 25 minutes, 120 s per command, observations truncated to 6,000 characters,
    the last 12 exchanges kept in context.
  * Sampling: temperature 0.2, seed 1, context 16k.
* **Command:** the organisers' own, with a custom agent import path:
  `harbor run -p <task> -a crucible.agents.ollama_bash:OllamaBashAgent -m gemma4:e2b -k 1 -o <out> --no-delete -y`
  (Harbor 0.25.0, `scripts/run_agents.py`).
* **Model:** `gemma4:e2b`, Gemma 4, 5.1B parameters, Q4_K_M quantisation.
* **Isolation is recorded, not assumed.** Every trajectory records `ls -d /tests /solution` →
  "No such file or directory": the agent cannot see the verifier's tests or the reference solution.

## Results

| Task | Reward | F2P passed | P2P broken | Agent steps | Stop | Agent time |
|---|---|---|---|---|---|---|
| M1 `click-response-files` | 0.0 | 0/22 | 0 | 6 | done | 158 s |
| M4 `click-option-conflicts` | 0.0 | 0/19 | 0 | 2 | done | 10 s |
| M2 `click-duration-type` | 0.0 | 0/23 | 0 | 10 | done | 381 s |
| M3 `click-choice-prefix` | 0.0 | 0/18 | 0 | 2 | done | 20 s |
| M6 `click-sensitive-options` | 0.0 | 0/15 | 0 | 3 | done | 44 s |

**What the trajectories show.** In all five tasks the model never read a source file and never ran a
test. Instead it wrote code blind and then declared DONE:
* M1: it ran the same Python script against `parser.py` five times, and each time it failed with a
  `SyntaxError`.
* M4: it created a new, unused `src/click/option.py` containing an invented `Option` class.

So the zero scores measure the model, not unfair tasks. No run got as far as a plausible attempt at
the feature.

## What this does and does not show

* **It shows** that the tasks are not trivially solvable: a 5B general model with a standard bash
  scaffold scores 0.0 on all five.
* **It shows** that the full loop works with a real agent, not only nop and oracle. A custom agent runs
  through the organisers' Harbor command, the verifier grades it, and nothing it does breaks the
  pass_to_pass guard.
* **It does not show** that a capable agent can solve the tasks from the instruction alone. That
  upper bound is still unmeasured; this is the main open item.

## Why the runs stopped

The batch also included Qwen 3.5 2B. It was stopped during its first task (M1) at the project
owner's request, because the laptop was lagging:
* Ollama held 7.6 GB of the machine's 16 GB of RAM;
* 7.6 of 8 GB of swap was in use;
* the disk is 97% full.

The Qwen run left no result and none is reported. Running a stronger model (about 7B) on this
machine would bring the same memory and disk pressure, so the decision was to record these results
and stop.

## Development note

A first smoke run of M2, before the opening repository listing was added, also scored 0.0: the model
wrote to `click/types.py`, a path that does not exist. That run is superseded by the M2 run above and
is not part of the results.

## Evidence

`evidence/phase-f/click/agents/` contains `results.json`. For each task it also contains
`gemma4_e2b/<M>/`, with the full `trajectory.json`, the verifier's `grading.json`, Harbor's
`trial_result.json` and the stdout log. All files are redacted.
