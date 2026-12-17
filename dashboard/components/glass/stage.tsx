"use client"

import { useEffect } from "react"
import { applyGlass, loadGlass } from "./theme"
import { cn } from "@/lib/utils"

/** Full-bleed family photo + protective scrim; switches the shadcn tokens to glass while mounted. */
export function GlassStage({ children, drawer, className }: { children: React.ReactNode; drawer?: boolean; className?: string }) {
  useEffect(() => {
    const r = document.documentElement
    r.dataset.glass = ""
    applyGlass(loadGlass())
    return () => {
      delete r.dataset.glass
      delete r.dataset.glassLight
    }
  }, [])
  return (
    <div className={cn("g-stage", className)} data-drawer={drawer ? "" : undefined}>
      {children}
    </div>
  )
}

/** Shield holding a heart: "a companion that protects", not a lock. */
export function GlassLogo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={cn("g-logo", className)} aria-hidden style={{ width: "calc(40 * var(--u))", height: "calc(40 * var(--u))" }}>
      <rect width="40" height="40" rx="12" fill="var(--g-accent)" />
      <path d="M20 8.5 29 12v7.4c0 5.6-3.8 10.2-9 12.1-5.2-1.9-9-6.5-9-12.1V12z" fill="none" stroke="var(--on-accent)" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M20 25.4s-5-3-5-6.4a2.7 2.7 0 0 1 5-1.5 2.7 2.7 0 0 1 5 1.5c0 3.4-5 6.4-5 6.4z" fill="var(--on-accent)" />
    </svg>
  )
}
