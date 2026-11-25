import { ChevronRight } from "lucide-react"
import { useEffect, useState } from "react"

import { fmt, Metric, Of, reward, Section, Tag, Th } from "@/components/evidence"
import { Table, TableBody, TableCell, TableHeader, TableRow } from "@/components/ui/table"
import { type AgentRun, type AgentStep, evidence } from "@/data/evidence"
import { cn } from "@/lib/utils"

const runs = evidence.agent_runs
const titleOf = (f: string) => evidence.tasks.find((t) => t.feature === f)?.title ?? f
const hidden = (r: AgentRun) => (r.visibility.match(/No such file or directory/g) ?? []).length === 2
const ratio = (s: string) => s.split("/").map(Number) as [number, number]

function Lead() {
  const model = runs[0]?.model ?? "—"
  return (
    <div className="pt-14 pb-9 sm:pt-16">
      <p className="mb-4 text-xs font-semibold tracking-[0.08em] text-ember uppercase">
        Local agent baseline
      </p>
      <h1 className="max-w-[22em] text-[28px] leading-[1.15] font-semibold tracking-[-0.022em] text-balance sm:text-[34px]">
        A small local model attempted every task through Harbor and scored {reward(0)} on each.
      </h1>
      <p className="mt-4 max-w-[44em] text-base text-pretty text-ink-2">
        <span className="num text-[0.92em]">{model}</span> (Gemma 4, 5.1B, run by Ollama on this laptop) drove
        a minimal bash-loop agent inside each task container, graded by the same verifier as the oracle. It
        shows the whole loop works with a real agent and that no task is trivially solvable. It does not
        measure what a capable agent can do: that upper bound is still open.
      </p>
    </div>
  )
}

function Metrics() {
  const f2p = runs.reduce((n, r) => n + ratio(r.f2p)[0], 0)
  const f2pTotal = runs.reduce((n, r) => n + ratio(r.f2p)[1], 0)
  const broken = runs.reduce((n, r) => n + r.p2p_broken, 0)
  return (
    <div className="grid grid-cols-1 border-y border-t-rule-strong sm:grid-cols-2 lg:grid-cols-4">
      <Metric
        value={<Of a={runs.filter((r) => r.reward === 0).length} b={runs.length} />}
        label="runs scored 0.0"
        note={
          runs.every((r) => r.exception === null && r.agent_stop === "done")
            ? "Every run ended with the model saying DONE; none crashed or timed out."
            : "Some runs ended abnormally; see the table."
        }
      />
      <Metric
        value={<Of a={f2p} b={f2pTotal} />}
        label="fail-to-pass tests passed"
        note="The model never ran a test or read the source it was changing."
      />
      <Metric
        value={String(broken)}
        label="pass-to-pass tests broken"
        note="Nothing the agent did broke click's existing behaviour."
      />
      <Metric
        value={<Of a={runs.filter(hidden).length} b={runs.length} />}
        label="runs with tests and solution hidden"
        note={
          <>
            Recorded in each run: <span className="num">ls /tests /solution</span> finds neither.
          </>
        }
      />
    </div>
  )
}

function Runs() {
  return (
    <Section id="runs" title="Runs" note="One Harbor trial per task, in approval order.">
      <div className="border-t border-t-rule-strong">
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <Th>Task</Th>
              <Th className="text-right">Reward</Th>
              <Th className="text-right">Fail → pass</Th>
              <Th className="text-right">P2P broken</Th>
              <Th className="text-right">Steps</Th>
              <Th className="text-right">Agent time</Th>
              <Th className="text-right">Tokens in / out</Th>
            </TableRow>
          </TableHeader>
          <TableBody>
            {runs.map((r) => (
              <TableRow key={r.feature}>
                <TableCell className="min-w-[220px] py-3 pl-0 whitespace-normal">
                  <span className="num text-xs text-muted-foreground">{r.feature}</span>
                  <a
                    href={`#/task/${r.feature}`}
                    className="mt-0.5 block leading-snug font-semibold underline decoration-rule-strong underline-offset-[3px] transition-colors duration-150 hover:decoration-ember"
                  >
                    {titleOf(r.feature)}
                  </a>
                </TableCell>
                <TableCell className="num py-3 text-right font-semibold">{reward(r.reward)}</TableCell>
                <TableCell className="num py-3 text-right">{r.f2p}</TableCell>
                <TableCell className="num py-3 text-right">{r.p2p_broken}</TableCell>
                <TableCell className="py-3 text-right">
                  <span className="num">{r.agent_steps}</span>
                  <span className="text-muted-foreground"> · {r.agent_stop}</span>
                </TableCell>
                <TableCell className="num py-3 text-right">{r.agent_seconds.toFixed(0)} s</TableCell>
                <TableCell className="num py-3 pr-0 text-right whitespace-nowrap">
                  {fmt(r.tokens_in)} / {fmt(r.tokens_out)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </Section>
  )
}

/* ---------- Trajectories ---------- */

function Clip({ text, lines = 10, className }: { text: string; lines?: number; className?: string }) {
  const [all, setAll] = useState(false)
  const rows = text.replace(/\n$/, "").split("\n")
  const long = rows.length > lines
  return (
    <div>
      <pre
        className={cn(
          "num overflow-x-auto rounded-md border bg-card px-3 py-2 text-[12px] leading-[1.6] whitespace-pre",
          className,
        )}
      >
        {long && !all ? rows.slice(0, lines).join("\n") : rows.join("\n")}
      </pre>
      {long && (
        <button
          type="button"
          onClick={() => setAll((a) => !a)}
          className="mt-1.5 rounded-md px-1.5 py-0.5 text-[12.5px] text-ink-2 transition-[background-color,transform] duration-150 -ml-1.5 hover:bg-muted active:scale-[0.97]"
        >
          {all ? "Show less" : `Show all ${rows.length} lines`}
        </button>
      )}
    </div>
  )
}

function Step({ s, n }: { s: AgentStep; n: number }) {
  return (
    <li className="grid gap-x-4 gap-y-2 border-b py-4 sm:grid-cols-[2.5rem_1fr]">
      <div className="num text-[12.5px] text-muted-foreground">{String(n).padStart(2, "0")}</div>
      <div className="min-w-0 space-y-2.5">
        {s.reply !== undefined && (
          <div>
            <div className="mb-1 text-[12px] text-muted-foreground">model reply</div>
            <p className="max-w-[72ch] text-[13.5px] leading-relaxed whitespace-pre-wrap text-ink-2">
              {s.reply.length > 600 ? `${s.reply.slice(0, 600)}…` : s.reply}
            </p>
            {s.action && (
              <div className="mt-1.5">
                <Tag>{s.action}</Tag>
              </div>
            )}
          </div>
        )}
        {s.cmd !== undefined && (
          <div>
            <div className="mb-1 text-[12px] text-muted-foreground">command</div>
            <Clip text={s.cmd} />
          </div>
        )}
        {s.obs ? (
          <div>
            <div className="mb-1 text-[12px] text-muted-foreground">observation</div>
            <Clip text={s.obs} lines={8} className="text-ink-2" />
          </div>
        ) : null}
      </div>
    </li>
  )
}

function Trajectory({ r }: { r: AgentRun }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="border-b">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center gap-3 py-3.5 text-left transition-colors duration-150 hover:bg-muted/60"
      >
        <ChevronRight
          className={cn(
            "size-4 shrink-0 text-muted-foreground transition-transform duration-150",
            open && "rotate-90",
          )}
        />
        <span className="num text-[12.5px] font-semibold text-ember">{r.feature}</span>
        <span className="min-w-0 flex-1 truncate text-sm font-semibold">{titleOf(r.feature)}</span>
        <span className="num shrink-0 text-[12.5px] text-muted-foreground">
          {r.steps.length} steps · {reward(r.reward)}
        </span>
      </button>
      {open && (
        <div className="pb-6 sm:pl-7">
          <div className="mb-1 text-[12px] text-muted-foreground">isolation check, before the first step</div>
          <Clip text={r.visibility} className="text-ink-2" />
          <ol className="mt-2">
            {r.steps.map((s, i) => (
              <Step key={i} s={s} n={i + 1} />
            ))}
          </ol>
          <p className="num mt-3 text-[12px] text-muted-foreground">{r.sources.join(" · ")}</p>
        </div>
      )}
    </div>
  )
}

function Trajectories() {
  return (
    <Section
      id="trajectories"
      title="Trajectories"
      note="Every command the model ran and what it saw back, unedited apart from path redaction."
    >
      <div className="border-t border-t-rule-strong">
        {runs.map((r) => (
          <Trajectory key={r.feature} r={r} />
        ))}
      </div>
    </Section>
  )
}

function Setup() {
  return (
    <Section id="setup" title="Setup" note="So the run can be repeated.">
      <dl className="grid grid-cols-1 gap-x-8 border-t border-t-rule-strong pt-1 text-[13.5px] sm:grid-cols-[11rem_1fr]">
        {[
          [
            "Agent",
            "crucible.agents.ollama_bash:OllamaBashAgent: one bash block per turn, run in the task container; DONE ends the run.",
          ],
          ["Model", "gemma4:e2b through Ollama's local API; temperature 0.2, seed 1, 16k context."],
          [
            "Limits",
            "50 steps, 25 minutes, 120 s per command, observations cut to 6,000 characters, last 12 exchanges kept.",
          ],
          [
            "Command",
            "harbor run -p <task> -a crucible.agents.ollama_bash:OllamaBashAgent -m gemma4:e2b -k 1 -o <out> --no-delete -y",
          ],
          ["Cost", "$0: no paid API, nothing downloaded."],
        ].map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="pt-3 text-muted-foreground sm:pb-3">{k}</dt>
            <dd
              className={cn("pb-3 sm:pt-3 sm:border-b-0", k === "Command" && "num text-[12.5px] break-all")}
            >
              {v}
            </dd>
          </div>
        ))}
      </dl>
    </Section>
  )
}

export function AgentsPage() {
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [])
  return (
    <>
      <Lead />
      <Metrics />
      <Runs />
      <Trajectories />
      <Setup />
      <footer className="mt-16 border-t pt-5 pb-12 text-[13px] text-muted-foreground">
        Read from <span className="num">evidence/phase-f/click/agents/</span>; write-up in{" "}
        <span className="num">docs/PHASE_F5_LOCAL_AGENTS.md</span>.
      </footer>
    </>
  )
}
