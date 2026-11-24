import raw from "./evidence.json"

export type Reward = { reward: number; expected: number; pass: boolean; seconds: number }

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
  sources: string[]
}

// Generated from evidence/ by scripts/build_ui_data.py; never edited by hand.
export const evidence = raw as unknown as Evidence
