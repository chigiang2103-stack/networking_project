"use client"

import { useEffect, useState } from "react"

/** The current time, refreshed every 30 s so "bây giờ" and the time left stay true while a page is open. */
export function useNow(): Date {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 30_000)
    return () => clearInterval(t)
  }, [])
  return now
}
