import raw from "./evidence.json"

export type Reward = { reward: number; expected: number; pass: boolean; seconds: number }

export type Twin = {
  twin_id: string
  target: string
  population: "discovery" | "holdout"
  rationale: string
  classification: "attributed" | "collateral" | "misattributed" | "survived" | "invalid"
  reward: number
  failing_target: string[]
  failing_other: string[]
  failing_regression: string[]
  file: string
  old: string
  new: string
}

export type Mutant = {
  mutant_id: string
  file: string
  line: number
  operator: string
  old: string
  new: string
  result: "killed" | "survived"
  reward: number
  by_requirements?: string[]
  feature_tests_failed?: number
  regression_failed?: number
  killed_only_by_regression?: boolean
  note: { text: string; source: string } | null
}

export type Task = {
  feature: string
  task_id: string
  title: string
  requirements: Record<string, string>
  fail_to_pass: number
  guards: number
  pass_to_pass: number
  per_requirement: Record<string, number>
  local: { base: number; reference: number }
  harbor: { nop: Reward; oracle: Reward }
  twins: {
    total: number
    attributed: number
    collateral: number
    misattributed: number
    survived: number
    invalid: number
  }
  mutants: { generated: number; valid: number; killed: number; score: number }
  approval: { approver: string; quote: string }
  model_calls: number
  agent: { model: string; reward: number; f2p: string; p2p_broken: number; steps: number } | null
  detail: {
    instruction: string
    fail_to_pass_tests: string[]
    guard_tests: string[]
    twins: Twin[]
    mutants: Mutant[]
    census: { image: string; stable_pass: number; flaky: number; failing: number }
    harbor_command: { nop: string; oracle: string }
    agent_run: {
      seconds: number
      agent_seconds: number
      agent_stop: string
      tokens_in: number
      tokens_out: number
      trial_dir: string
    } | null
  }
  sources: string[]
}

export type CrossRun = {
  solution: string
  verifier: string
  status: string
  reward: number
  f2p_passed: number
  f2p_total: number
  p2p_broken: number
}

export type CrossPair = {
  a: string
  b: string
  shared_files: string[]
  shared_functions: string[]
  shared_fail_to_pass: number
  instruction_jaccard_5gram: number
}

export type Cross = {
  features: Record<string, { task_id: string; files: string[]; functions: string[]; fail_to_pass: number }>
  runs: CrossRun[]
  pairs: CrossPair[]
  all_zero: boolean
  max_instruction_jaccard: number
}

export type AgentStep = { i: string | number; cmd?: string; obs?: string; reply?: string; action?: string | null }

export type AgentRun = {
  model: string
  feature: string
  task_id: string
  reward: number
  f2p: string
  p2p_broken: number
  agent_steps: number
  agent_stop: string
  agent_seconds: number
  seconds: number
  tokens_in: number
  tokens_out: number
  trial_dir: string
  exception: string | null
  visibility: string
  steps: AgentStep[]
  sources: string[]
}

export type Evidence = {
  generated_from_commit: string
  harbor_version: string
  repo: { name: string; ref: string; commit: string; license: string }
  totals: {
    tasks: number
    fail_to_pass: number
    pass_to_pass: number
    mutants_killed: number
    mutants_valid: number
    twins: number
    twins_attributed: number
    twins_survived: number
    twins_misattributed: number
    harbor_checks: number
    harbor_checks_passed: number
    cross_runs: number
    cross_runs_zero: number
    max_instruction_jaccard: number
    model_calls: number
    spend_usd: number
  }
  tasks: Task[]
  cross: Cross
  agent_runs: AgentRun[]
  sources: string[]
}

// Generated from evidence/ by scripts/build_ui_data.py; never edited by hand.
export const evidence = raw as unknown as Evidence

export const taskByFeature = (f: string) => evidence.tasks.find((t) => t.feature === f)
