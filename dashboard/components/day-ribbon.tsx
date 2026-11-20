"use client"

import { useRef, useState } from "react"
import gsap from "gsap"
import { useGSAP } from "@gsap/react"
import { vnSlot } from "@/lib/schedule"
import { formatMinutes, formatSeconds } from "@/lib/time"
import type { PolicyInput } from "@/lib/types"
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
            row[i] === "1" ? cn("h-full", onInk ? "bg-[#36c79c]" : "bg-brand") : cn("h-1/3", onInk ? "bg-white/15" : "bg-muted"),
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

/** Today at a glance: time used against the day's limit, and where "now" sits in the allowed hours. */
export function DayRibbon({ usedSec, limitSec, policy, aside }: { usedSec: number; limitSec: number | null; policy: PolicyInput; aside?: React.ReactNode }) {
  const ref = useRef<HTMLElement>(null)
  const [{ day, slot }] = useState(() => vnSlot(new Date()))
  const row = policy.schedule[day] ?? ""
  // from the server: today's quota + minutes given today; null once "Bỏ giới hạn hôm nay" was sent
  const limitMin = limitSec == null ? null : Math.floor(limitSec / 60)
  const usedMin = Math.floor(usedSec / 60)
  const pct = limitMin == null ? 0 : limitMin > 0 ? Math.min(100, (usedMin / limitMin) * 100) : 100
  const allowedNow = row[slot] === "1"

  useGSAP(
    () => {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
      gsap.from(".fill", { scaleX: 0, duration: 0.9, ease: "power3.out", transformOrigin: "left", clearProps: "transform" }) // not "all": width is inline
    },
    { scope: ref },
  )

  return (
    <section ref={ref} aria-labelledby="today-h" className="rounded-3xl border bg-card p-5 sm:p-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 id="today-h" className="text-base font-medium text-muted-foreground">
          Hôm nay con đã dùng máy
        </h2>
        {aside}
      </div>
      <p className="mt-2 text-5xl leading-none font-bold tracking-tight tabular-nums sm:text-6xl">{formatSeconds(usedSec)}</p>
      <div
        role="progressbar"
        aria-label="Thời gian đã dùng so với hạn mức hôm nay"
        aria-valuemin={0}
        aria-valuemax={limitMin ?? usedMin}
        aria-valuenow={limitMin == null ? usedMin : Math.min(limitMin, usedMin)}
        className="mt-6 h-2 overflow-hidden rounded-full bg-muted"
      >
        <div className={cn("fill h-full rounded-full", pct >= 100 ? "bg-sun" : "bg-brand")} style={{ width: `${pct}%` }} />
      </div>
      <p className="mt-2 text-sm text-muted-foreground">
        {limitMin == null
          ? "Hôm nay không giới hạn số phút (bạn đã bỏ giới hạn); khung giờ vẫn áp dụng"
          : usedMin < limitMin
            ? `Còn ${formatMinutes(limitMin - usedMin)} trong hạn mức ${formatMinutes(limitMin)}`
            : `Đã dùng hết hạn mức ${formatMinutes(limitMin)}`}
      </p>

      <SlotBars row={row} current={slot} className="mt-8 h-12" />
      <div aria-hidden className="mt-4 flex justify-between text-xs text-muted-foreground tabular-nums">
        <span>0 giờ</span>
        <span>6</span>
        <span>12</span>
        <span>18</span>
        <span>24 giờ</span>
      </div>
      <p className="mt-4 flex items-center gap-2 text-sm font-medium">
        <span aria-hidden className={cn("size-2.5 rounded-full", allowedNow ? "bg-brand" : "bg-muted-foreground")} />
        {allowedNow ? "Bây giờ đang trong giờ được dùng máy" : "Bây giờ ngoài giờ được dùng máy"}
      </p>
    </section>
  )
}
