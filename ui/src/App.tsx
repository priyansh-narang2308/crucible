import { useEffect, useState } from "react"

import { SiteHeader } from "@/components/site-header"
import { TooltipProvider } from "@/components/ui/tooltip"
import { taskByFeature } from "@/data/evidence"
import { AgentsPage } from "@/pages/agents"
import { CrossPage } from "@/pages/cross"
import { Overview } from "@/pages/overview"
import { NotFound, TaskPage } from "@/pages/task"

/** Hash routing keeps the single-file build working straight from disk. */
function useRoute() {
  const [hash, setHash] = useState(() => window.location.hash || "#/")
  useEffect(() => {
    const on = () => setHash(window.location.hash || "#/")
    window.addEventListener("hashchange", on)
    return () => window.removeEventListener("hashchange", on)
  }, [])
  return hash
}

function Page({ route }: { route: string }) {
  if (route === "#/cross") return <CrossPage />
  if (route === "#/agents") return <AgentsPage />
  const m = /^#\/task\/([^/]+)$/.exec(route)
  if (!m) return <Overview />
  const t = taskByFeature(decodeURIComponent(m[1]))
  return t ? <TaskPage t={t} /> : <NotFound />
}

export default function App() {
  const route = useRoute()
  return (
    <TooltipProvider delayDuration={250}>
      <SiteHeader route={route} />
      <main className="mx-auto max-w-280 px-4 sm:px-8">
        <Page route={route} />
      </main>
    </TooltipProvider>
  )
}
