import { Monitor, Moon, Sun } from "lucide-react"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { evidence } from "@/data/evidence"
import { type ThemeChoice, useTheme } from "@/lib/theme"
import { cn } from "@/lib/utils"

function Mark() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" className="shrink-0">
      <path
        d="M4 5h16l-2.2 12.2A3.4 3.4 0 0 1 14.45 20h-4.9a3.4 3.4 0 0 1-3.35-2.8Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path d="M8.2 12.5h7.6" stroke="var(--ember)" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  )
}

const icons = { system: Monitor, light: Sun, dark: Moon } as const

const NAV = [
  ["#/", "Tasks"],
  ["#/cross", "Cross-task"],
  ["#/agents", "Agent runs"],
] as const

export function SiteHeader({ route }: { route: string }) {
  const [theme, setTheme] = useTheme()
  const { repo } = evidence
  const Icon = icons[theme]

  return (
    <header className="sticky top-0 z-10 border-b bg-background/90 backdrop-blur supports-[backdrop-filter]:bg-background/75">
      <div className="mx-auto flex h-14 max-w-[1120px] items-center gap-2 px-4 sm:gap-5 sm:px-8">
        <a href="#/" className="flex items-center gap-2.5 font-semibold tracking-tight">
          <Mark />
          Crucible
        </a>
        <div className="hidden min-w-0 items-center gap-3 text-[13px] text-muted-foreground lg:flex">
          <span className="text-rule-strong" aria-hidden="true">/</span>
          <span className="truncate">
            {repo.name} <span className="num">{repo.ref}</span>
          </span>
          <span className="num hidden md:inline">{repo.commit.slice(0, 7)}</span>
          <span className="hidden lg:inline">{repo.license}</span>
        </div>
        <div className="flex-1" />
        <nav aria-label="Pages" className="flex items-center gap-0.5 text-[13px]">
          {NAV.map(([href, label]) => {
            const active = href === "#/" ? route === "#/" || route.startsWith("#/task/") : route === href
            return (
              <a
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "rounded-md px-2 py-1 whitespace-nowrap transition-[background-color,color] duration-150 hover:bg-muted hover:text-foreground",
                  active ? "font-semibold text-foreground" : "text-muted-foreground",
                )}
              >
                {label}
              </a>
            )
          })}
        </nav>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" aria-label={`Theme: ${theme}`}>
              <Icon className="size-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-36">
            <DropdownMenuLabel className="text-xs text-muted-foreground">Theme</DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuRadioGroup value={theme} onValueChange={(v) => setTheme(v as ThemeChoice)}>
              <DropdownMenuRadioItem value="system">System</DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="light">Light</DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="dark">Dark</DropdownMenuRadioItem>
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  )
}
