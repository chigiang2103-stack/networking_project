"use client"

import { useRef } from "react"
import gsap from "gsap"
import { useGSAP } from "@gsap/react"
import { cn } from "@/lib/utils"

/** A day drawn as 48 half-hours: tall bars are the hours the child may use the computer. Decorative. */
export function SlotBars({ row, current, onInk, className }: { row: string; current?: number; onInk?: boolean; className?: string }) {
  const ref = useRef<HTMLDivElement>(null)
  useGSAP(
    () => {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
      gsap.from(".slot", { scaleY: 0.15, opacity: 0, duration: 0.55, stagger: 0.012, ease: "power3.out", transformOrigin: "bottom", clearProps: "transform,opacity" })
    },
    { scope: ref },
  )
  return (
    <div ref={ref} aria-hidden className={cn("relative flex items-end gap-[2px] sm:gap-[3px]", className)}>
      {Array.from({ length: 48 }, (_, i) => (
        <span
          key={i}
          className={cn(
            "slot flex-1 rounded-[3px]",
            row[i] === "1" ? cn("h-full", onInk ? "bg-[#36c79c]" : "bg-brand") : cn("h-1/3", onInk ? "bg-foreground/15" : "bg-muted"),
          )}
        />
      ))}
      {current !== undefined && (
        // "now" pointer under the current half-hour
        <span
          className="absolute -bottom-2.5 size-0 -translate-x-1/2 border-x-[5px] border-b-[7px] border-x-transparent border-b-foreground"
          style={{ left: `${((current + 0.5) / 48) * 100}%` }}
        />
      )}
    </div>
  )
}
