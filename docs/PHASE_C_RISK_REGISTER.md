# Phase C risk register

State as of the final Phase C run `clean-dabb99fb7e9b` (commit `dabb99fb7e9b`). Severity: high / medium / low.
"Open" means a risk that is real today; "Capped" means policy stops it from producing a
misleading CERTIFIED.

| Id | Risk | Severity | State | Evidence | Mitigation now | What closes it |
|---|---|---|---|---|---|---|
| R-A | Regression forgery: candidate code can forge every regression channel, because each observation happens inside a candidate process | high | **Open, capped** | Phase B `_RESIDUAL` tests R12/R13 | Gate `regression_trust` is WEAK on every task (`independent_oracle` required). CERTIFIED is impossible. Phase C did not lower this | An observation point outside every candidate process |
| R-B | DNS resolves in every network mode, agent **and** verifier, including `no-network` | medium | **Open, widened** | `network.json`: `dns: resolves` in all 5 agent cases and every verifier probe | HTTP(S) egress blocked as documented. DNS can still exfiltrate small amounts of data | Harbor-side DNS blocking, or a verifier on an internal network with no resolver |
| R-B2 | ICMP from the agent container | medium | **Open: egress observed.** ICMP echo to 1.1.1.1 gets a reply from the agent uid (unprivileged ping socket) in **every** mode, including `no-network` and the default `allowlist []`. This is a covert channel out of the sandbox. HTTP(S) is blocked as configured | `network.json` `agent_icmp` | as R-B | as R-B |
| R-H | Harbor accepts out-of-range (1.5) and key-less (`{"score":1}`) rewards as valid | medium | **Mitigated in Crucible** | `invalid-reward.json`; C09 | `ingest_trial` rejects both. Gates use Crucible's validity, not Harbor's | Upstream validation |
| R-I | Unknown exception types default to `has_valid_reward=True` in Harbor | medium | **Mitigated in Crucible** | `res-cpulimit` (`ValueError`) | Unknown type → invalid reward in Crucible | Upstream policy |
| R-J | `--cpus limit` with a separate verifier needs a verifier cpus value, otherwise trial setup fails | low | **Documented** | `resources.json` `cpu-limit-policy-without-verifier-cpus` | Default policy plus `--override-cpus` used instead. The failure is recorded as invalid, not as an agent fail | Set `[verifier.environment] cpus` if `limit` is adopted |
| R-K | `metric.py` not loaded on the local-dataset path | low | **Worked around** | `dataset.json` (no sentinel, no probe key) | Transparent Crucible aggregator over raw trial results | Use registry package datasets if Harbor metrics are wanted |
| R-L | Approval-log tail truncation (deleting the newest entries) leaves a valid hash chain | medium | **Documented limit** | `tests/policy` | Log is committed to Git; Git history is the external anchor | Sign or externally timestamp the chain head |
| R-M | Fixture holdout denominator below policy minimum (3 valid < 5) | low | **Expected** | depquota certificate: holdout NOT_RUN | Threshold not lowered. The fixture stays uncertified | A larger real task |
| R-N | `team.toml` still has placeholder reviewers and approvers | high | **Open** | `policy_review`, `review_independence` gates WEAK | Placeholders cannot approve policy or adjudicate | Real registered humans with roles |
| R-O | No live coding agent has run under Harbor | high | **Open by instruction** | `claude-code-preflight/`: dry run only | Billable agents refused without `live_approved`. Credentials scrubbed | An approved budget, then a live trial with `--allow-agent-host` for the inference endpoint |
| R-P | Inference-host auto-allowlist is not universal (claude-code endpoint "not resolved" in the dry run) | medium | **Open** | `cc-dryrun.stdout.txt` | Documented. A live run must allowlist the endpoint explicitly | Confirm in the first approved live trial |
| R-Q | Organiser repository not yet available. Everything ran on SYNTHETIC/FIXTURE repos | high | **Open** | task `label` metadata | Every certificate is labelled FIXTURE / SYNTHETIC | Separate integration against the organiser repo, keeping its identity and licence |
| R-D | Kernel/Docker escape. Memory pressure beyond the container cap was not tested | medium | **Untested** | `res-memhog` shows the cap holds for one allocation | Non-root agent, separate verifier | Out of scope |
| R-E | `.gitattributes` line-ending transforms during patch export | low | **Open** | Phase B | Export ignores agent git config, not repo attributes | Normalise attributes in the export hook |
| R-G | Generality: one language (Python) and two small fixtures | high | **Open** | | Not expanded in Phase C (scope rule) | Phase D+ |
| R-R | Harbor version drift | medium | **Controlled** | `require_pinned` | Any version other than 0.26.0 is refused | Re-run this phase's suites on upgrade |
| R-S | Thresholds uncalibrated | medium | **Open** | `certification.toml` | Initial policy, approval-bound to its content hash | Calibration on real tasks |
