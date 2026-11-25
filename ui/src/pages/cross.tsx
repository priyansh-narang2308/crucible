import { useEffect } from "react"

import { Metric, Of, reward, Section, Th } from "@/components/evidence"
import { Table, TableBody, TableCell, TableHeader, TableRow } from "@/components/ui/table"
import { evidence } from "@/data/evidence"
import { cn } from "@/lib/utils"

const order = evidence.tasks.map((t) => t.feature)
const titleOf = (f: string) => evidence.tasks.find((t) => t.feature === f)?.title ?? f

function Lead() {
  return (
    <div className="pt-14 pb-9 sm:pt-16">
      <p className="mb-4 text-xs font-semibold tracking-[0.08em] text-ember uppercase">Cross-task check</p>
      <h1 className="max-w-[22em] text-[28px] leading-[1.15] font-semibold tracking-[-0.022em] text-balance sm:text-[34px]">
        No task&apos;s solution passes another task&apos;s tests.
      </h1>
      <p className="mt-4 max-w-[44em] text-base text-pretty text-ink-2">
        Five tasks from one repository could quietly overlap: a solution to one might satisfy part of another,
        or two instructions might describe the same change. Each reference solution is graded by every other
        task&apos;s verifier, and every pair is compared for shared code, shared tests and shared wording.
      </p>
    </div>
  )
}

function Metrics() {
  const c = evidence.cross
  const zero = c.runs.filter((r) => r.reward === 0).length
  const f2pPassed = c.runs.reduce((n, r) => n + r.f2p_passed, 0)
  const sharedTests = c.pairs.reduce((n, p) => n + p.shared_fail_to_pass, 0)
  const sharingFiles = c.pairs.filter((p) => p.shared_files.length).length
  return (
    <div className="grid grid-cols-1 border-y border-t-rule-strong sm:grid-cols-2 lg:grid-cols-4">
      <Metric
        value={<Of a={zero} b={c.runs.length} />}
        label="cross-runs score 0.0"
        note={
          f2pPassed === 0
            ? "Not one of the other tasks' fail-to-pass tests passes, in any run."
            : `${f2pPassed} of the other tasks' fail-to-pass tests pass across all runs.`
        }
      />
      <Metric
        value={String(sharedTests)}
        label="shared fail-to-pass tests"
        note={`Across all ${c.pairs.length} pairs of tasks.`}
      />
      <Metric
        value={c.max_instruction_jaccard.toFixed(3)}
        label="highest instruction overlap"
        note="Jaccard similarity of word 5-grams, the most similar pair."
      />
      <Metric
        value={<Of a={sharingFiles} b={c.pairs.length} />}
        label="pairs editing a common file"
        note="Same module, different code: the verifiers still score 0.0."
      />
    </div>
  )
}

/* ---------- Matrix ---------- */

function Matrix() {
  const runs = evidence.cross.runs
  const cell = (s: string, v: string) => runs.find((r) => r.solution === s && r.verifier === v)
  return (
    <Section
      id="matrix"
      title="Solution × verifier"
      note="Rows are reference solutions, columns the verifier that grades them. The diagonal is the task's own Harbor oracle run."
    >
      <div className="overflow-x-auto border-t border-t-rule-strong">
        <table className="w-full min-w-[330px] sm:min-w-[620px] border-collapse text-sm">
          <thead>
            <tr>
              <th className="w-12 pt-3 sm:w-[30%] pb-2.5 text-left text-[11.5px] font-semibold tracking-[0.04em] text-muted-foreground uppercase">
                <span className="hidden sm:inline">Solution ↓ · verifier →</span>
              </th>
              {order.map((v) => (
                <th
                  key={v}
                  scope="col"
                  className="num pt-3 pb-2.5 text-center text-[12.5px] font-semibold text-muted-foreground"
                >
                  {v}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {order.map((s) => (
              <tr key={s} className="border-t">
                <th scope="row" className="py-2.5 pr-4 text-left font-normal">
                  <a href={`#/task/${s}`} className="group block">
                    <span className="num text-[12.5px] font-semibold">{s}</span>
                    <span className="mt-0.5 hidden max-w-[300px] truncate text-[12.5px] text-muted-foreground group-hover:text-foreground sm:block">
                      {titleOf(s)}
                    </span>
                  </a>
                </th>
                {order.map((v) => {
                  if (s === v) {
                    const t = evidence.tasks.find((x) => x.feature === s)!
                    return (
                      <td key={v} className="p-1">
                        <div className="flex h-14 flex-col items-center justify-center rounded-md bg-ok-soft text-ok">
                          <span className="num font-semibold">{reward(t.harbor.oracle.reward)}</span>
                          <span className="text-[11px]">
                            <span className="hidden sm:inline">own · </span>
                            <span className="num">
                              {t.fail_to_pass}/{t.fail_to_pass}
                            </span>
                          </span>
                        </div>
                      </td>
                    )
                  }
                  const r = cell(s, v)
                  return (
                    <td key={v} className="p-1">
                      <div
                        className={cn(
                          "flex h-14 flex-col items-center justify-center rounded-md border",
                          r && r.reward > 0 ? "border-destructive text-destructive" : "bg-card",
                        )}
                        title={
                          r
                            ? `${s} solution on ${v}'s verifier: reward ${reward(r.reward)}, ${r.f2p_passed}/${r.f2p_total} fail-to-pass, ${r.p2p_broken} pass-to-pass broken`
                            : undefined
                        }
                      >
                        {r ? (
                          <>
                            <span className="num font-semibold">{reward(r.reward)}</span>
                            <span className="num text-[11px] text-muted-foreground">
                              {r.f2p_passed}/{r.f2p_total}
                              {r.p2p_broken > 0 && ` · ${r.p2p_broken} broken`}
                            </span>
                          </>
                        ) : (
                          <span className="text-muted-foreground">—</span>
                        )}
                      </div>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 max-w-[64em] text-[13px] text-muted-foreground">
        Each cell gives the reward and how many of the verifier&apos;s fail-to-pass tests pass.{" "}
        {evidence.cross.runs.every((r) => r.p2p_broken === 0) &&
          "No cross-run breaks any of click's own tests."}
      </p>
    </Section>
  )
}

/* ---------- Pairs ---------- */

function Pairs() {
  const { pairs } = evidence.cross
  const sorted = [...pairs].sort((x, y) => y.instruction_jaccard_5gram - x.instruction_jaccard_5gram)
  return (
    <Section id="pairs" title="Pairs" note="Every pair of tasks, most similar instructions first.">
      <div className="border-t border-t-rule-strong">
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <Th>Pair</Th>
              <Th>Shared files</Th>
              <Th>Shared classes / functions</Th>
              <Th className="text-right">Shared tests</Th>
              <Th className="text-right">Instruction 5-gram Jaccard</Th>
            </TableRow>
          </TableHeader>
          <TableBody>
            {sorted.map((p) => (
              <TableRow key={`${p.a}-${p.b}`}>
                <TableCell className="num py-3 pl-0 font-semibold whitespace-nowrap">
                  {p.a} <span className="font-normal text-muted-foreground">·</span> {p.b}
                </TableCell>
                <TableCell className="num py-3 text-[12.5px] text-ink-2">
                  {p.shared_files.length ? p.shared_files.join(", ") : <None />}
                </TableCell>
                <TableCell className="num py-3 text-[12.5px] text-ink-2">
                  {p.shared_functions.length ? p.shared_functions.join(", ") : <None />}
                </TableCell>
                <TableCell className="num py-3 text-right">{p.shared_fail_to_pass}</TableCell>
                <TableCell className="num py-3 pr-0 text-right">
                  {p.instruction_jaccard_5gram.toFixed(3)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <p className="mt-3 max-w-[64em] text-[13px] text-muted-foreground">
        A shared class such as <span className="num">Command</span> means both reference patches edit that
        class. The matrix above is the test that matters: neither solution scores on the other&apos;s
        verifier.
      </p>
    </Section>
  )
}

function None() {
  return <span className="font-sans text-muted-foreground">none</span>
}

/* ---------- Footprint ---------- */

function Footprint() {
  const f = evidence.cross.features
  return (
    <Section
      id="footprint"
      title="What each reference changes"
      note="Files and top-level definitions the reference patch touches."
    >
      <ul className="grid grid-cols-1 border-t border-t-rule-strong sm:grid-cols-2 lg:grid-cols-3">
        {order.map((k) => (
          <li key={k} className="border-b py-4 pr-5">
            <a href={`#/task/${k}`} className="group">
              <span className="num text-[12.5px] font-semibold text-ember">{k}</span>
              <span className="ml-2 text-[13.5px] font-semibold group-hover:underline">{titleOf(k)}</span>
            </a>
            <div className="num mt-2 text-[12px] leading-relaxed text-ink-2">{f[k].files.join(", ")}</div>
            <div className="num mt-1 text-[12px] leading-relaxed text-muted-foreground">
              {f[k].functions.join(", ")}
            </div>
          </li>
        ))}
      </ul>
    </Section>
  )
}

export function CrossPage() {
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [])
  return (
    <>
      <Lead />
      <Metrics />
      <Matrix />
      <Pairs />
      <Footprint />
      <footer className="mt-16 border-t pt-5 pb-12 text-[13px] text-muted-foreground">
        Read from <span className="num">evidence/phase-f/click/cross_task.json</span>, written by{" "}
        <span className="num">scripts/cross_task_check.py</span>.
      </footer>
    </>
  )
}
