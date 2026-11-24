import { Fragment, type ReactNode } from "react"

/*
 * A deliberately small Markdown renderer for the task instructions (our own files):
 * headings, paragraphs, nested bullet/numbered lists, fenced code, `code` and **bold**.
 * Kept local so the UI needs no extra dependency.
 */

type Block =
  | { kind: "h"; level: number; text: string }
  | { kind: "p"; text: string }
  | { kind: "code"; text: string }
  | { kind: "list"; ordered: boolean; start: number; items: Block[][] }

const MARKER = /^(\s*)([*-]|\d+\.)\s+/
const indentOf = (l: string) => l.length - l.trimStart().length

function parse(lines: string[]): Block[] {
  const out: Block[] = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    if (!line.trim()) {
      i++
      continue
    }
    if (line.trimStart().startsWith("```")) {
      const body: string[] = []
      i++
      while (i < lines.length && !lines[i].trimStart().startsWith("```")) body.push(lines[i++])
      i++
      out.push({ kind: "code", text: body.join("\n") })
      continue
    }
    const h = /^(#{1,4})\s+(.*)$/.exec(line)
    if (h) {
      out.push({ kind: "h", level: h[1].length, text: h[2] })
      i++
      continue
    }
    const m = MARKER.exec(line)
    if (m) {
      const base = indentOf(line)
      const ordered = /\d/.test(m[2])
      const items: Block[][] = []
      while (i < lines.length) {
        const mm = MARKER.exec(lines[i])
        if (!mm || indentOf(lines[i]) !== base || /\d/.test(mm[2]) !== ordered) break
        const col = mm[0].length
        const body = [lines[i].slice(col)]
        i++
        while (i < lines.length) {
          const l = lines[i]
          if (l.trim() && indentOf(l) <= base) break
          if (!l.trim()) {
            const next = lines.slice(i + 1).find((x) => x.trim())
            if (!next || indentOf(next) <= base) break
          }
          body.push(l.slice(Math.min(indentOf(l), col)))
          i++
        }
        items.push(parse(body))
        while (i < lines.length && !lines[i].trim()) {
          const next = lines.slice(i + 1).find((x) => x.trim())
          const nm = next ? MARKER.exec(next) : null
          if (next && nm && indentOf(next) === base) i++
          else break
        }
      }
      out.push({
        kind: "list",
        ordered,
        start: Number.parseInt(m[2]) || 1,
        items,
      })
      continue
    }
    const para: string[] = []
    while (
      i < lines.length &&
      lines[i].trim() &&
      !MARKER.test(lines[i]) &&
      !/^#{1,4}\s/.test(lines[i]) &&
      !lines[i].trimStart().startsWith("```")
    )
      para.push(lines[i++].trim())
    out.push({ kind: "p", text: para.join(" ") })
  }
  return out
}

function inline(text: string): ReactNode[] {
  return text.split(/(`[^`]+`)/g).map((part, i) => {
    if (part.startsWith("`") && part.endsWith("`") && part.length > 1)
      return (
        <code key={i} className="num rounded-[4px] bg-muted px-1 py-px text-[0.86em] text-foreground">
          {part.slice(1, -1)}
        </code>
      )
    return (
      <Fragment key={i}>
        {part.split(/(\*\*[^*]+\*\*)/g).map((s, j) =>
          s.startsWith("**") && s.endsWith("**") ? (
            <strong key={j} className="font-semibold text-foreground">
              {s.slice(2, -2)}
            </strong>
          ) : (
            s
          ),
        )}
      </Fragment>
    )
  })
}

function render(blocks: Block[], depth = 0): ReactNode[] {
  return blocks.map((b, i) => {
    switch (b.kind) {
      case "h":
        return b.level === 1 ? null : (
          <h3
            key={i}
            className="mt-7 mb-2 text-[15px] font-semibold tracking-[-0.005em] text-foreground first:mt-0"
          >
            {inline(b.text)}
          </h3>
        )
      case "p":
        return (
          <p key={i} className="mt-2.5 first:mt-0">
            {inline(b.text)}
          </p>
        )
      case "code":
        return (
          <pre key={i} className="num mt-2.5 overflow-x-auto rounded-md bg-muted p-3 text-[12.5px]">
            {b.text}
          </pre>
        )
      case "list": {
        const Tag = b.ordered ? "ol" : "ul"
        return (
          <Tag
            key={i}
            start={b.ordered ? b.start : undefined}
            className={
              "mt-2.5 space-y-1.5 pl-5 first:mt-0 marker:text-muted-foreground " +
              (b.ordered ? "list-decimal marker:num" : depth ? "list-[circle]" : "list-disc")
            }
          >
            {b.items.map((item, j) => (
              <li key={j} className="pl-1">
                {render(item, depth + 1)}
              </li>
            ))}
          </Tag>
        )
      }
    }
  })
}

export function Inline({ text }: { text: string }) {
  return <>{inline(text)}</>
}

export function Markdown({ source }: { source: string }) {
  return <>{render(parse(source.replace(/\r\n/g, "\n").split("\n")))}</>
}
