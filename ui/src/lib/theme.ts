import { useEffect, useState } from "react"

export type ThemeChoice = "system" | "light" | "dark"

const KEY = "crucible-theme"

function read(): ThemeChoice {
  try {
    const v = localStorage.getItem(KEY)
    return v === "light" || v === "dark" ? v : "system"
  } catch {
    return "system"
  }
}

function apply(choice: ThemeChoice) {
  const root = document.documentElement
  root.classList.toggle("dark", choice === "dark")
  root.classList.toggle("light", choice === "light")
}

/** Per-viewer theme preference; "system" follows prefers-color-scheme. */
export function useTheme() {
  const [choice, setChoice] = useState<ThemeChoice>(read)

  useEffect(() => {
    apply(choice)
    try {
      if (choice === "system") localStorage.removeItem(KEY)
      else localStorage.setItem(KEY, choice)
    } catch {
      /* storage unavailable: the choice still applies for this visit */
    }
  }, [choice])

  return [choice, setChoice] as const
}
