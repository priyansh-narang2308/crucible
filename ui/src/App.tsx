import { useEffect, useState } from "react"

import { SiteHeader } from "@/components/site-header"
import { TooltipProvider } from "@/components/ui/tooltip"
import { Overview } from "@/pages/overview"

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

export default function App() {
  const route = useRoute()
  return (
    <TooltipProvider delayDuration={250}>
      <SiteHeader />
      <main className="mx-auto max-w-[1120px] px-4 sm:px-8">
        {route === "#/" ? <Overview /> : <Overview />}
      </main>
    </TooltipProvider>
  )
}
