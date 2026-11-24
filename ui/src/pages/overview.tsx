import { Check } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { evidence, type Task } from "@/data/evidence"
import { cn } from "@/lib/utils"

const fmt = (n: number) => n.toLocaleString("en-US")
const reward = (n: number) => n.toFixed(1)

/* ---------- Lead ---------- */

function Lead() {
  const { repo, totals } = evidence
  return (
    <div className="pt-14 pb-9 sm:pt-16">
      <p className="mb-4 text-xs font-semibold uppercase tracking-[0.08em] text-ember">
        Track 1 · Coding Task Factory
      </p>
      <h1 className="max-w-[21em] text-[28px] leading-[1.15] font-semibold tracking-[-0.022em] text-balance sm:text-[34px]">
        {totals.tasks} feature tasks from {repo.name}, each with tests that are themselves tested.
      </h1>
      <p className="mt-4 max-w-[44em] text-base text-pretty text-ink-2">
        Crucible turns a repository into Harbor-ready feature tasks. Before a task ships, its hidden
        tests must reject deliberately wrong solutions, requirement by requirement, and the
        organisers' <span className="num text-[0.92em]">harbor run</span> must score the empty
        solution 0.0 and the reference 1.0.
      </p>
    </div>
  )
}

/* ---------- Metrics ---------- */

type MetricProps = { value: React.ReactNode; label: string; note: React.ReactNode }

function Metric({ value, label, note }: MetricProps) {
  return (
    <div className="py-5 sm:px-6 sm:first:pl-0 [&+&]:border-t sm:[&+&]:border-t-0 sm:[&:nth-child(n+3)]:border-t lg:[&:nth-child(n+3)]:border-t-0 sm:[&:nth-child(2n)]:border-l lg:[&+&]:border-l lg:[&:nth-child(3)]:pl-6 sm:[&:nth-child(3)]:pl-0">
      <div className="num text-[30px] leading-none font-semibold tracking-[-0.03em]">{value}</div>
      <div className="mt-2.5 text-sm font-semibold">{label}</div>
      <div className="mt-1 text-[13px] leading-snug text-muted-foreground">{note}</div>
    </div>
  )
}

function Of({ a, b }: { a: number; b: number }) {
  return (
    <>
      {fmt(a)}
      <span className="text-[17px] font-medium tracking-[-0.01em] text-muted-foreground"> / {fmt(b)}</span>
    </>
  )
}

function Metrics() {
  const t = evidence.totals
  return (
    <div>
      <div className="grid grid-cols-1 border-y border-t-rule-strong sm:grid-cols-2 lg:grid-cols-4">
        <Metric
          value={fmt(t.fail_to_pass)}
          label="fail-to-pass tests"
          note={`Across ${t.tasks} tasks; each fails on the base commit and passes with the reference.`}
        />
        <Metric
          value={<Of a={t.mutants_killed} b={t.mutants_valid} />}
          label="mutants killed"
          note="Automatic mutations of every added line; the one survivor is equivalent under the spec."
        />
        <Metric
          value={<Of a={t.twins_attributed} b={t.twins} />}
          label="near-miss twins attributed"
          note={`Caught by their own requirement's tests. ${t.twins_survived} survived, ${t.twins_misattributed} misattributed.`}
        />
        <Metric
          value={<Of a={t.cross_runs_zero} b={t.cross_runs} />}
          label="cross-solutions score 0.0"
          note="Each task's solution graded by every other task's verifier: no overlap."
        />
      </div>
      <dl className="flex flex-wrap gap-x-7 gap-y-1.5 pt-3.5 text-[13px] text-muted-foreground">
        <Fact k="Harbor checks passed" v={`${t.harbor_checks_passed}/${t.harbor_checks}`} />
        <Fact k="pass-to-pass guard" v={`${fmt(t.pass_to_pass)} tests`} />
        <Fact k="Harbor" v={evidence.harbor_version} />
        <Fact k="model calls" v={fmt(t.model_calls)} />
        <Fact k="spend" v={`$${t.spend_usd}`} />
      </dl>
    </div>
  )
}

function Fact({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex gap-1.5">
      <dt>{k}</dt>
      <dd className="num font-semibold text-foreground">{v}</dd>
    </div>
  )
}

/* ---------- Pipeline ---------- */

const STEPS: { name: string; what: string; kind?: "gate" | "authored" }[] = [
  { name: "Discover", what: "Read the repository and score candidate features against upstream." },
  { name: "Approve", what: "A person approves candidates; the decision is hash-chained.", kind: "gate" },
  { name: "Specify", what: "Contract, instruction, reference patch, tests and twins.", kind: "authored" },
  { name: "Census", what: "The repo's own suite, run 3× in the task image; flaky tests are excluded." },
  { name: "Split", what: "Fails on base and passes with the reference → fail-to-pass." },
  { name: "Package", what: "Spec-format task: Dockerfile, task.toml, tests, solution." },
  { name: "Verify", what: "Local verifier: base must score 0.0, the reference 1.0." },
  { name: "Twins", what: "Near-miss solutions must fail their own requirement's tests." },
  { name: "Mutants", what: "Mutations of every added line must be caught." },
  { name: "Harbor", what: "The organisers' nop and oracle runs: 0.0 and 1.0." },
]

function Pipeline() {
  return (
    <section className="pt-14">
      <SectionHead title="Pipeline" note="Every task goes through every step; any failure stops it." />
      <ol className="grid grid-cols-1 border-t sm:grid-cols-2 lg:grid-cols-5">
        {STEPS.map((s, i) => (
          <li
            key={s.name}
            className={cn(
              "border-b py-4 pr-4",
              "sm:[&:nth-child(2n)]:border-l sm:[&:nth-child(2n)]:pl-4",
              "lg:[&:nth-child(2n)]:border-l-0 lg:[&:nth-child(2n)]:pl-0 lg:[&:not(:nth-child(5n+1))]:border-l lg:[&:not(:nth-child(5n+1))]:pl-4",
            )}
          >
            <div className={cn("num text-[11.5px]", s.kind ? "text-ember" : "text-muted-foreground")}>
              {String(i + 1).padStart(2, "0")}
              {s.kind === "gate" && " · human gate"}
              {s.kind === "authored" && " · scripted"}
            </div>
            <div className="mt-1.5 font-semibold">{s.name}</div>
            <div className="mt-0.5 text-[13px] leading-snug text-ink-2">{s.what}</div>
          </li>
        ))}
      </ol>
    </section>
  )
}

/* ---------- Task table ---------- */

function Ratio({ a, b, hint }: { a: number; b: number; hint?: string }) {
  const pct = b ? (a / b) * 100 : 0
  return (
    <div className="inline-block text-right">
      <span className="num font-semibold">
        {a}
        <span className="font-normal text-muted-foreground">/{b}</span>
      </span>
      <span
        className="mt-1.5 ml-auto block h-[3px] w-16 overflow-hidden rounded-full bg-track"
        role="img"
        aria-label={`${Math.round(pct)}%`}
      >
        <span className="block h-full rounded-full bg-ink-2" style={{ width: `${pct}%` }} />
      </span>
      {hint && <span className="mt-1 block text-[12px] whitespace-nowrap text-muted-foreground">{hint}</span>}
    </div>
  )
}

function HarborCell({ t }: { t: Task }) {
  const ok = t.harbor.nop.pass && t.harbor.oracle.pass
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <div className="inline-flex flex-col items-end gap-1.5">
          <span className="num whitespace-nowrap">
            {reward(t.harbor.nop.reward)}
            <span className="mx-1 text-muted-foreground">→</span>
            {reward(t.harbor.oracle.reward)}
          </span>
          {ok && (
            <Badge className="gap-1 rounded-[5px] border-0 bg-ok-soft px-1.5 text-[11px] font-semibold text-ok">
              <Check className="size-3" strokeWidth={3} />
              expected
            </Badge>
          )}
        </div>
      </TooltipTrigger>
      <TooltipContent side="left" className="num text-xs">
        nop {reward(t.harbor.nop.reward)} in {t.harbor.nop.seconds}s · oracle {reward(t.harbor.oracle.reward)} in{" "}
        {t.harbor.oracle.seconds}s
      </TooltipContent>
    </Tooltip>
  )
}

function TaskTable() {
  return (
    <section className="pt-14">
      <SectionHead
        title="Tasks"
        note={`Base ${evidence.repo.ref} at ${evidence.repo.commit.slice(0, 7)}, in approval order.`}
      />
      <div className="border-t border-t-rule-strong">
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <Th>Task</Th>
              <Th className="text-right">Req.</Th>
              <Th className="text-right">Fail → pass</Th>
              <Th className="text-right">Harbor nop → oracle</Th>
              <Th className="text-right">Twins</Th>
              <Th className="text-right">Mutants</Th>
              <Th className="text-right">Local agent</Th>
            </TableRow>
          </TableHeader>
          <TableBody>
            {evidence.tasks.map((t) => (
              <TableRow key={t.feature} className="align-top">
                <TableCell className="max-w-[300px] py-4 pl-0 whitespace-normal">
                  <div className="num text-xs text-muted-foreground">{t.feature}</div>
                  <div className="mt-0.5 leading-snug font-semibold">{t.title}</div>
                  <div className="num mt-0.5 text-xs text-muted-foreground">{t.task_id}</div>
                </TableCell>
                <TableCell className="num py-4 text-right">{Object.keys(t.requirements).length}</TableCell>
                <TableCell className="py-4 text-right">
                  <span className="num font-semibold">{t.fail_to_pass}</span>
                  {t.guards > 0 && (
                    <span className="mt-1 block text-[12px] text-muted-foreground">+{t.guards} guard</span>
                  )}
                </TableCell>
                <TableCell className="py-4 text-right">
                  <HarborCell t={t} />
                </TableCell>
                <TableCell className="py-4 text-right">
                  <Ratio
                    a={t.twins.attributed}
                    b={t.twins.total}
                    hint={`${t.twins.collateral} collateral · ${t.twins.survived} survived`}
                  />
                </TableCell>
                <TableCell className="py-4 text-right">
                  <Ratio a={t.mutants.killed} b={t.mutants.valid} />
                </TableCell>
                <TableCell className="py-4 pr-0 text-right">
                  {t.agent ? (
                    <>
                      <span className="num">{reward(t.agent.reward)}</span>
                      <span className="mt-1 block text-[12px] whitespace-nowrap text-muted-foreground">
                        {t.agent.model} · {t.agent.f2p}
                      </span>
                    </>
                  ) : (
                    <span className="text-muted-foreground">not run</span>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <p className="mt-3 max-w-[60em] text-[13px] text-muted-foreground">
        Collateral twins also break another requirement's tests or one of click's own tests, a real
        coupling rather than a test defect. The local agent is Gemma 4 (5.1B) through Ollama; it
        scored 0.0 on every task without reading the code.
      </p>
    </section>
  )
}

function Th({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <TableHead
      className={cn(
        "h-auto pt-3 pb-2.5 text-[11.5px] font-semibold tracking-[0.04em] whitespace-nowrap text-muted-foreground uppercase first:pl-0 last:pr-0",
        className,
      )}
    >
      {children}
    </TableHead>
  )
}

/* ---------- Shared ---------- */

function SectionHead({ title, note }: { title: string; note: string }) {
  return (
    <div className="mb-4 flex flex-wrap items-baseline gap-x-4 gap-y-1">
      <h2 className="text-[19px] font-semibold tracking-[-0.012em]">{title}</h2>
      <p className="text-[13.5px] text-muted-foreground">{note}</p>
    </div>
  )
}

function Sources() {
  const files = [...evidence.tasks.flatMap((t) => t.sources), ...evidence.sources]
  return (
    <footer className="mt-16 border-t pt-5 pb-12 text-[13px] text-muted-foreground">
      Every number on this page is read from the committed evidence by{" "}
      <span className="num">scripts/build_ui_data.py</span> (commit{" "}
      <span className="num">{evidence.generated_from_commit}</span>); none is typed by hand.
      <details className="mt-2.5">
        <summary className="w-fit cursor-pointer text-ink-2">Source files ({files.length})</summary>
        <ul className="mt-2.5 list-disc gap-8 pl-5 sm:columns-2">
          {files.map((f) => (
            <li key={f} className="num text-xs leading-7 break-inside-avoid">
              {f}
            </li>
          ))}
        </ul>
      </details>
    </footer>
  )
}

export function Overview() {
  return (
    <>
      <Lead />
      <Metrics />
      <Pipeline />
      <TaskTable />
      <Sources />
    </>
  )
}
