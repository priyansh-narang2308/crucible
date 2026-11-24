import { ArrowLeft, ArrowRight, ChevronRight } from "lucide-react"
import { useEffect, useState } from "react"

import { Fact, fmt, Metric, Of, reward, SectionHead, Th } from "@/components/evidence"
import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHeader, TableRow } from "@/components/ui/table"
import { evidence, type Mutant, type Task, type Twin } from "@/data/evidence"
import { Inline, Markdown } from "@/lib/markdown"
import { cn } from "@/lib/utils"

const testName = (id: string) => id.split("::").pop() ?? id
const testFile = (id: string) => id.split("::")[0]
const reqOf = (id: string) => /::test_r(\d+)_/.exec(id)?.[1]

/* ---------- Small pieces ---------- */

type Tone = "ok" | "warn" | "bad" | "plain"

function Tag({ tone = "plain", children }: { tone?: Tone; children: React.ReactNode }) {
  return (
    <Badge
      className={cn(
        "h-5 rounded-[5px] border-0 px-1.5 text-[11px] font-semibold",
        tone === "ok" && "bg-ok-soft text-ok",
        tone === "warn" && "bg-ember-soft text-ember",
        tone === "bad" && "bg-destructive/12 text-destructive",
        tone === "plain" && "bg-muted text-ink-2",
      )}
    >
      {children}
    </Badge>
  )
}

const twinTone = (c: Twin["classification"]): Tone =>
  c === "attributed" ? "ok" : c === "collateral" ? "plain" : "bad"

function Code({ children }: { children: React.ReactNode }) {
  return <code className="num rounded-[4px] bg-muted px-1 py-px text-[0.86em]">{children}</code>
}

function Diff({ old, next }: { old: string; next: string }) {
  const rows = [
    ...old.split("\n").map((l) => ["-", l] as const),
    ...next.split("\n").map((l) => ["+", l] as const),
  ]
  return (
    <pre className="num overflow-x-auto rounded-md border bg-card py-2 text-[12px] leading-[1.6]">
      {rows.map(([sign, l], i) => (
        <div
          key={i}
          className={cn(
            "px-3 whitespace-pre",
            sign === "-" ? "bg-destructive/7 text-ink-2" : "bg-ok-soft/70 text-foreground",
          )}
        >
          <span aria-hidden="true" className="mr-3 select-none text-muted-foreground">
            {sign}
          </span>
          {l || " "}
        </div>
      ))}
    </pre>
  )
}

function Section({
  id,
  title,
  note,
  children,
}: {
  id: string
  title: string
  note: React.ReactNode
  children: React.ReactNode
}) {
  return (
    <section id={id} className="scroll-mt-20 pt-14">
      <SectionHead title={title} note={note} />
      {children}
    </section>
  )
}

/* ---------- Header ---------- */

function Header({ t }: { t: Task }) {
  return (
    <div className="pt-10 pb-8 sm:pt-12">
      <a
        href="#/"
        className="inline-flex items-center gap-1.5 text-[13px] text-muted-foreground transition-colors duration-150 hover:text-foreground"
      >
        <ArrowLeft className="size-3.5" />
        All tasks
      </a>
      <p className="num mt-6 mb-3 text-xs text-ember">
        {t.feature} · {t.task_id}
      </p>
      <h1 className="max-w-[24em] text-[26px] leading-[1.18] font-semibold tracking-[-0.02em] text-balance sm:text-[32px]">
        {t.title}
      </h1>
      <p className="mt-3.5 text-[13.5px] text-muted-foreground">
        Approved by <span className="num text-ink-2">{t.approval.approver}</span>: “{t.approval.quote}”.{" "}
        {t.model_calls === 0 ? "Built with no model calls." : `${t.model_calls} model calls.`}
      </p>
    </div>
  )
}

function Verdict({ t }: { t: Task }) {
  const d = t.detail
  return (
    <div>
      <div className="grid grid-cols-1 border-y border-t-rule-strong sm:grid-cols-2 lg:grid-cols-4">
        <Metric
          value={fmt(t.fail_to_pass)}
          label="fail-to-pass tests"
          note={
            <>
              {Object.keys(t.requirements).length} requirements
              {t.guards > 0 && `, plus ${t.guards} guard`}. Base scores {reward(t.local.base)}, reference{" "}
              {reward(t.local.reference)}.
            </>
          }
        />
        <Metric
          value={
            <>
              {reward(t.harbor.nop.reward)}
              <span className="mx-1.5 text-[20px] text-muted-foreground">→</span>
              {reward(t.harbor.oracle.reward)}
            </>
          }
          label="Harbor nop → oracle"
          note={`${t.harbor.nop.seconds.toFixed(1)}s and ${t.harbor.oracle.seconds.toFixed(1)}s, ${t.harbor.nop.pass && t.harbor.oracle.pass ? "both as expected" : "not as expected"}.`}
        />
        <Metric
          value={<Of a={t.twins.attributed} b={t.twins.total} />}
          label="twins attributed"
          note={`${t.twins.collateral} collateral, ${t.twins.survived} survived, ${t.twins.misattributed} misattributed.`}
        />
        <Metric
          value={<Of a={t.mutants.killed} b={t.mutants.valid} />}
          label="mutants killed"
          note={
            t.mutants.killed === t.mutants.valid
              ? "Every mutation of the added lines is caught."
              : `${t.mutants.valid - t.mutants.killed} survived; see below.`
          }
        />
      </div>
      <dl className="flex flex-wrap gap-x-7 gap-y-1.5 pt-3.5 text-[13px] text-muted-foreground">
        <Fact k="pass-to-pass" v={`${fmt(t.pass_to_pass)} tests`} />
        <Fact k="census" v={`${fmt(d.census.stable_pass)} stable · ${d.census.flaky} flaky`} />
        <Fact k="image" v={d.census.image} />
      </dl>
    </div>
  )
}

const NAV = [
  ["requirements", "Requirements"],
  ["instruction", "Instruction"],
  ["tests", "Tests"],
  ["twins", "Twins"],
  ["mutants", "Mutants"],
  ["agent", "Local agent"],
] as const

function Jump() {
  return (
    <nav aria-label="On this page" className="mt-9 flex flex-wrap gap-x-1 gap-y-1 text-[13px]">
      {NAV.map(([id, label]) => (
        <button
          key={id}
          type="button"
          onClick={() => document.getElementById(id)?.scrollIntoView({ block: "start" })}
          className="rounded-md px-2 py-1 text-ink-2 transition-[background-color,transform] duration-150 first:-ml-2 hover:bg-muted active:scale-[0.97]"
        >
          {label}
        </button>
      ))}
    </nav>
  )
}

/* ---------- Requirements ---------- */

function Requirements({ t }: { t: Task }) {
  const { twins, mutants } = t.detail
  return (
    <Section
      id="requirements"
      title="Requirements"
      note="From the contract. Each needs at least two tests and is probed by its own twins."
    >
      <ol className="border-t border-t-rule-strong">
        {Object.entries(t.requirements).map(([r, text]) => {
          const tw = twins.filter((x) => x.target === r)
          const mu = mutants.filter((m) => m.by_requirements?.includes(r)).length
          return (
            <li key={r} className="grid gap-x-6 gap-y-2.5 border-b py-4 sm:grid-cols-[3rem_1fr_15rem]">
              <div className="num text-sm font-semibold text-ember">{r}</div>
              <p className="max-w-[62ch] text-[14.5px] leading-relaxed text-pretty">
                <Inline text={text} />
              </p>
              <dl className="grid grid-cols-[auto_1fr] content-start gap-x-3 gap-y-1.5 text-[13px] text-muted-foreground">
                <dt>tests</dt>
                <dd className="num font-semibold text-foreground">{t.per_requirement[r] ?? 0}</dd>
                <dt>twins</dt>
                <dd className="flex flex-wrap gap-1">
                  {tw.map((x) => (
                    <Tag key={x.twin_id} tone={twinTone(x.classification)}>
                      {x.classification}
                    </Tag>
                  ))}
                </dd>
                <dt>mutants</dt>
                <dd>
                  <span className="num font-semibold text-foreground">{mu}</span> caught by its tests
                </dd>
              </dl>
            </li>
          )
        })}
      </ol>
    </Section>
  )
}

/* ---------- Instruction ---------- */

function Instruction({ t }: { t: Task }) {
  return (
    <Section
      id="instruction"
      title="Instruction"
      note={
        <>
          The task's <span className="num">instruction.md</span>, verbatim: all the agent is told. The tests
          stay hidden.
        </>
      }
    >
      <div className="border-t border-t-rule-strong pt-6">
        <div className="max-w-[68ch] text-[14.5px] leading-[1.65] text-ink-2">
          <Markdown source={t.detail.instruction} />
        </div>
      </div>
    </Section>
  )
}

/* ---------- Tests ---------- */

function Tests({ t }: { t: Task }) {
  const { fail_to_pass_tests: f2p, guard_tests: guards } = t.detail
  const groups = Object.keys(t.requirements).map((r) => ({
    r,
    tests: f2p.filter((id) => `R${reqOf(id)}` === r),
  }))
  const file = f2p[0] ? testFile(f2p[0]) : ""
  return (
    <Section
      id="tests"
      title="Tests"
      note={
        <>
          {t.fail_to_pass} fail-to-pass in <span className="num">{file}</span>, plus{" "}
          {fmt(t.pass_to_pass - t.guards)} of click&apos;s own tests that must keep passing.
        </>
      }
    >
      <div className="grid grid-cols-1 border-t border-t-rule-strong sm:grid-cols-2">
        {groups.map(({ r, tests }) => (
          <div
            key={r}
            className="border-b py-4 sm:pr-6 sm:[&:nth-child(2n)]:border-l sm:[&:nth-child(2n)]:pl-6"
          >
            <div className="mb-2 flex items-baseline gap-2">
              <span className="num text-sm font-semibold text-ember">{r}</span>
              <span className="num text-xs text-muted-foreground">{tests.length} tests</span>
            </div>
            <ul className="space-y-1">
              {tests.map((id) => (
                <li key={id} className="num text-[12.5px] leading-snug break-all text-ink-2">
                  {testName(id)}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      {guards.length > 0 && (
        <p className="mt-3 text-[13px] text-muted-foreground">
          Guard{guards.length > 1 && "s"} (pass on base and with the reference, so kept as pass-to-pass):{" "}
          {guards.map((g) => (
            <Code key={g}>{testName(g)}</Code>
          ))}
          .
        </p>
      )}
    </Section>
  )
}

/* ---------- Twins ---------- */

function TwinRow({ x, total }: { x: Twin; total: number }) {
  const [open, setOpen] = useState(false)
  const failing = x.failing_target.length + x.failing_other.length + x.failing_regression.length
  return (
    <>
      <TableRow
        className="cursor-pointer align-top"
        onClick={() => setOpen((o) => !o)}
        data-state={open ? "selected" : undefined}
      >
        <TableCell className="min-w-[230px] py-3 pl-0 whitespace-normal">
          <button
            type="button"
            aria-expanded={open}
            className="flex items-start gap-1.5 text-left"
            onClick={(e) => {
              e.stopPropagation()
              setOpen((o) => !o)
            }}
          >
            <ChevronRight
              className={cn(
                "mt-0.5 size-3.5 shrink-0 text-muted-foreground transition-transform duration-150",
                open && "rotate-90",
              )}
            />
            <span>
              <span className="num block text-[12.5px] font-semibold break-all">{x.twin_id}</span>
              <span className="mt-0.5 block text-[13px] leading-snug text-ink-2">{x.rationale}</span>
            </span>
          </button>
        </TableCell>
        <TableCell className="num py-3 text-ember">{x.target}</TableCell>
        <TableCell className="hidden py-3 text-[13px] text-muted-foreground sm:table-cell">{x.population}</TableCell>
        <TableCell className="py-3 text-right">
          <span className="num">{x.failing_target.length}</span>
          <span className="text-muted-foreground"> / {failing}</span>
        </TableCell>
        <TableCell className="num py-3 text-right">{x.reward.toFixed(2)}</TableCell>
        <TableCell className="py-3 pr-0 text-right">
          <Tag tone={twinTone(x.classification)}>{x.classification}</Tag>
        </TableCell>
      </TableRow>
      {open && (
        <TableRow className="hover:bg-transparent">
          <TableCell colSpan={6} className="px-0 pt-1 pb-5 whitespace-normal">
            <div className="space-y-3 pl-5">
              <div className="num text-xs text-muted-foreground">{x.file}</div>
              <Diff old={x.old} next={x.new} />
              <FailList
                label={`Own requirement's tests that fail (${x.failing_target.length} of ${total})`}
                ids={x.failing_target}
              />
              <FailList label="Other requirements' tests that fail" ids={x.failing_other} />
              <FailList label="Click's own tests that fail" ids={x.failing_regression} />
            </div>
          </TableCell>
        </TableRow>
      )}
    </>
  )
}

function FailList({ label, ids }: { label: string; ids: string[] }) {
  if (!ids.length) return null
  return (
    <div>
      <div className="text-[12.5px] text-muted-foreground">{label}</div>
      <ul className="mt-1 space-y-0.5">
        {ids.map((id) => (
          <li key={id} className="num text-[12px] break-all text-ink-2">
            {testName(id)}
            {testFile(id) !== testFile(ids[0]) && (
              <span className="text-muted-foreground"> · {testFile(id)}</span>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

function Twins({ t }: { t: Task }) {
  return (
    <Section
      id="twins"
      title="Twins"
      note="Plausible wrong solutions, each aimed at one requirement. Discovery twins shaped the tests; holdout twins were only run after."
    >
      <div className="border-t border-t-rule-strong">
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <Th>Twin</Th>
              <Th>Req.</Th>
              <Th className="hidden sm:table-cell">Set</Th>
              <Th className="text-right">Own / all failing</Th>
              <Th className="text-right">Reward</Th>
              <Th className="text-right">Result</Th>
            </TableRow>
          </TableHeader>
          <TableBody>
            {t.detail.twins.map((x) => (
              <TwinRow key={x.twin_id} x={x} total={t.per_requirement[x.target] ?? 0} />
            ))}
          </TableBody>
        </Table>
      </div>
      <p className="mt-3 max-w-[64em] text-[13px] text-muted-foreground">
        Attributed: fails tests of its own requirement and nothing else. Collateral: also fails another
        requirement&apos;s tests or click&apos;s own, which is real coupling. Any reward below 1.0 means the
        verifier rejects it.
      </p>
    </Section>
  )
}

/* ---------- Mutants ---------- */

function MutantRow({ m }: { m: Mutant }) {
  const killed = m.result === "killed"
  return (
    <>
      <TableRow className="align-top">
        <TableCell className="py-2.5 pl-0">
          <div className="num text-[12.5px] whitespace-nowrap">{m.operator.replaceAll("_", " ")}</div>
          <div className="num mt-0.5 text-[11.5px] whitespace-nowrap text-muted-foreground">
            {m.file.replace("src/click/", "")}:{m.line}
          </div>
        </TableCell>
        <TableCell className="max-w-0 min-w-[220px] py-2.5 sm:w-[55%]">
          <div className="num truncate text-[12px] text-muted-foreground" title={m.old}>
            <span aria-hidden="true" className="mr-2 select-none">
              -
            </span>
            {m.old}
          </div>
          <div className="num truncate text-[12px]" title={m.new}>
            <span aria-hidden="true" className="mr-2 select-none text-muted-foreground">
              +
            </span>
            {m.new}
          </div>
        </TableCell>
        <TableCell className="py-2.5 text-right text-[13px] whitespace-nowrap text-muted-foreground">
          {killed ? (
            m.killed_only_by_regression ? (
              "click's own tests"
            ) : (
              <span className="num text-ember">{m.by_requirements?.join(" ")}</span>
            )
          ) : (
            "—"
          )}
        </TableCell>
        <TableCell className="py-2.5 pr-0 text-right">
          <Tag tone={killed ? "ok" : "warn"}>{m.result}</Tag>
        </TableCell>
      </TableRow>
      {m.note && (
        <TableRow className="hover:bg-transparent">
          <TableCell colSpan={4} className="px-0 pt-0 pb-3 whitespace-normal">
            <p className="max-w-[70ch] border-l-2 border-ember pl-3 text-[13px] leading-snug text-ink-2">
              {m.note.text} <span className="num text-muted-foreground">({m.note.source})</span>
            </p>
          </TableCell>
        </TableRow>
      )}
    </>
  )
}

function Mutants({ t }: { t: Task }) {
  const files = [...new Set(t.detail.mutants.map((m) => m.file))]
  return (
    <Section
      id="mutants"
      title="Mutants"
      note={
        <>
          Every line the reference adds to{" "}
          {files.map((f, i) => (
            <span key={f}>
              {i > 0 && ", "}
              <span className="num">{f}</span>
            </span>
          ))}{" "}
          is mutated automatically; each mutant must make the verifier score below 1.0.
        </>
      }
    >
      <div className="border-t border-t-rule-strong">
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <Th>Operator</Th>
              <Th>Change</Th>
              <Th className="text-right">Caught by</Th>
              <Th className="text-right">Result</Th>
            </TableRow>
          </TableHeader>
          <TableBody>
            {t.detail.mutants.map((m) => (
              <MutantRow key={m.mutant_id} m={m} />
            ))}
          </TableBody>
        </Table>
      </div>
    </Section>
  )
}

/* ---------- Agent ---------- */

function Agent({ t }: { t: Task }) {
  const a = t.agent
  const run = t.detail.agent_run
  return (
    <Section
      id="agent"
      title="Local agent"
      note="A small open model run through Harbor on this machine, as a baseline. Not a measure of task difficulty."
    >
      {a && run ? (
        <div className="border-t border-t-rule-strong pt-4">
          <dl className="grid grid-cols-2 gap-x-8 gap-y-4 sm:grid-cols-3 lg:grid-cols-6">
            <AgentFact k="model" v={a.model} />
            <AgentFact k="reward" v={reward(a.reward)} />
            <AgentFact k="fail-to-pass passed" v={a.f2p} />
            <AgentFact k="pass-to-pass broken" v={String(a.p2p_broken)} />
            <AgentFact k="steps" v={`${a.steps} · ${run.agent_stop}`} />
            <AgentFact k="tokens in / out" v={`${fmt(run.tokens_in)} / ${fmt(run.tokens_out)}`} />
          </dl>
          <p className="mt-4 text-[13px] text-muted-foreground">
            Trajectory and grading in <span className="num">{run.trial_dir}</span>.
          </p>
        </div>
      ) : (
        <p className="border-t border-t-rule-strong pt-4 text-sm text-muted-foreground">
          Not run on this task.
        </p>
      )}
    </Section>
  )
}

function AgentFact({ k, v }: { k: string; v: string }) {
  return (
    <div>
      <dt className="text-[12.5px] text-muted-foreground">{k}</dt>
      <dd className="num mt-1 text-[15px] font-semibold">{v}</dd>
    </div>
  )
}

/* ---------- Footer ---------- */

function Pager({ t }: { t: Task }) {
  const tasks = evidence.tasks
  const i = tasks.findIndex((x) => x.feature === t.feature)
  const prev = tasks[i - 1]
  const next = tasks[i + 1]
  return (
    <footer className="mt-16 border-t pt-5 pb-12">
      <div className="grid grid-cols-2 gap-4">
        <div>
          {prev && (
            <a href={`#/task/${prev.feature}`} className="group block w-fit">
              <span className="flex items-center gap-1 text-[12.5px] text-muted-foreground">
                <ArrowLeft className="size-3.5" /> Previous
              </span>
              <span className="mt-1 block text-sm font-semibold group-hover:underline">
                <span className="num mr-1.5 text-muted-foreground">{prev.feature}</span>
                {prev.title}
              </span>
            </a>
          )}
        </div>
        <div className="text-right">
          {next && (
            <a href={`#/task/${next.feature}`} className="group ml-auto block w-fit">
              <span className="flex items-center justify-end gap-1 text-[12.5px] text-muted-foreground">
                Next <ArrowRight className="size-3.5" />
              </span>
              <span className="mt-1 block text-sm font-semibold group-hover:underline">
                <span className="num mr-1.5 text-muted-foreground">{next.feature}</span>
                {next.title}
              </span>
            </a>
          )}
        </div>
      </div>
      <details className="mt-8 text-[13px] text-muted-foreground">
        <summary className="w-fit cursor-pointer text-ink-2">Source files ({t.sources.length})</summary>
        <ul className="mt-2.5 list-disc pl-5">
          {t.sources.map((f) => (
            <li key={f} className="num text-xs leading-7">
              {f}
            </li>
          ))}
        </ul>
      </details>
    </footer>
  )
}

export function TaskPage({ t }: { t: Task }) {
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [t.feature])
  return (
    <>
      <Header t={t} />
      <Verdict t={t} />
      <Jump />
      <Requirements t={t} />
      <Instruction t={t} />
      <Tests t={t} />
      <Twins t={t} />
      <Mutants t={t} />
      <Agent t={t} />
      <Pager t={t} />
    </>
  )
}

export function NotFound() {
  return (
    <div className="py-24">
      <p className="text-sm text-muted-foreground">No such task.</p>
      <a href="#/" className="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold hover:underline">
        <ArrowLeft className="size-3.5" /> All tasks
      </a>
    </div>
  )
}
