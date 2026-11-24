import { cn } from "@/lib/utils"
import { TableHead } from "@/components/ui/table"

export const fmt = (n: number) => n.toLocaleString("en-US")
export const reward = (n: number) => n.toFixed(1)

export type MetricProps = {
  value: React.ReactNode
  label: string
  note: React.ReactNode
}

export function Metric({ value, label, note }: MetricProps) {
  return (
    <div className="py-5 sm:px-6 sm:first:pl-0 [&+&]:border-t sm:[&+&]:border-t-0 sm:[&:nth-child(n+3)]:border-t lg:[&:nth-child(n+3)]:border-t-0 sm:[&:nth-child(2n)]:border-l lg:[&+&]:border-l lg:[&:nth-child(3)]:pl-6 sm:[&:nth-child(3)]:pl-0">
      <div className="num text-[30px] leading-none font-semibold tracking-[-0.03em]">{value}</div>
      <div className="mt-2.5 text-sm font-semibold">{label}</div>
      <div className="mt-1 text-[13px] leading-snug text-muted-foreground">{note}</div>
    </div>
  )
}

export function Of({ a, b }: { a: number; b: number }) {
  return (
    <>
      {fmt(a)}
      <span className="text-[17px] font-medium tracking-[-0.01em] text-muted-foreground"> / {fmt(b)}</span>
    </>
  )
}

export function Fact({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex gap-1.5">
      <dt>{k}</dt>
      <dd className="num font-semibold text-foreground">{v}</dd>
    </div>
  )
}

export function Ratio({ a, b, hint }: { a: number; b: number; hint?: string }) {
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

export function Th({ className, children }: { className?: string; children: React.ReactNode }) {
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

export function SectionHead({ title, note }: { title: string; note: React.ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-baseline gap-x-4 gap-y-1">
      <h2 className="text-[19px] font-semibold tracking-[-0.012em]">{title}</h2>
      <p className="text-[13.5px] text-muted-foreground">{note}</p>
    </div>
  )
}
