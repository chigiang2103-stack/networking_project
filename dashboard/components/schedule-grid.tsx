"use client"

import { useEffect, useRef, useState } from "react"
import { DAYS, slotLabel, type Grid } from "@/lib/schedule"
import { cn } from "@/lib/utils"

// same language as DayStrip: soft green on a solid line = allowed
const cell = (on: boolean) =>
  on ? "border-b-2 border-brand bg-brand-soft" : "bg-muted"

export function ScheduleGrid({
  grid,
  onChange,
}: {
  grid: Grid
  onChange: (g: Grid) => void
}) {
  const [day, setDay] = useState(0)
  const drag = useRef<boolean | null>(null) // value being painted while mouse is down
  const skipClick = useRef(false)
  const gridRef = useRef(grid)
  useEffect(() => {
    gridRef.current = grid
  }, [grid])

  useEffect(() => {
    const up = () => (drag.current = null)
    window.addEventListener("pointerup", up)
    return () => window.removeEventListener("pointerup", up)
  }, [])

  function set(d: number, i: number, v: boolean) {
    if (gridRef.current[d][i] === v) return
    const g = gridRef.current.map((r) => r.slice())
    g[d][i] = v
    gridRef.current = g
    onChange(g)
  }

  const cellLabel = (d: number, i: number) =>
    `${DAYS[d]} ${slotLabel(i)}–${slotLabel((i + 1) % 48)}`

  return (
    <div>
      {/* Mobile: one day at a time */}
      <div className="md:hidden">
        <div
          role="group"
          aria-label="Chọn ngày"
          className="mb-3 grid grid-cols-7 gap-1"
        >
          {DAYS.map((n, d) => (
            <button
              key={n}
              type="button"
              aria-pressed={day === d}
              onClick={() => setDay(d)}
              className={cn(
                "h-10 rounded-lg border text-sm font-medium focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                day === d
                  ? "border-primary bg-primary text-primary-foreground"
                  : "bg-card"
              )}
            >
              {d === 6 ? "CN" : `T${d + 2}`}
            </button>
          ))}
        </div>
        <p className="mb-2 text-sm text-muted-foreground">
          {DAYS[day]}: chạm vào ô để bật hoặc tắt
        </p>
        <div className="grid grid-cols-6 gap-1">
          {grid[day].map((on, i) => (
            <button
              key={i}
              type="button"
              aria-pressed={on}
              aria-label={cellLabel(day, i)}
              onClick={() => set(day, i, !on)}
              className={cn(
                "flex h-11 items-center justify-center rounded-sm text-xs tabular-nums focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                cell(on),
                !on && "text-muted-foreground"
              )}
            >
              {slotLabel(i)}
            </button>
          ))}
        </div>
      </div>

      {/* Desktop: 7 rows x 48 columns, drag to paint */}
      <div className="hidden select-none md:block">
        <div className="grid grid-cols-[4.5rem_repeat(48,minmax(0,1fr))] gap-px text-xs text-muted-foreground tabular-nums">
          <span />
          {Array.from({ length: 48 }, (_, i) => (
            <span key={i} className="overflow-visible whitespace-nowrap">
              {i % 4 === 0 ? i / 2 : ""}
            </span>
          ))}
        </div>
        {DAYS.map((n, d) => (
          <div
            key={n}
            className="mt-px grid grid-cols-[4.5rem_repeat(48,minmax(0,1fr))] items-center gap-px"
          >
            <span className="text-sm">{n}</span>
            {grid[d].map((on, i) => (
              <button
                key={i}
                type="button"
                aria-pressed={on}
                aria-label={cellLabel(d, i)}
                onPointerDown={(e) => {
                  if (e.pointerType !== "mouse") return
                  e.preventDefault()
                  skipClick.current = true
                  drag.current = !on
                  set(d, i, !on)
                }}
                onPointerEnter={() =>
                  drag.current !== null && set(d, i, drag.current)
                }
                onClick={() => {
                  if (skipClick.current) skipClick.current = false
                  else set(d, i, !on)
                }}
                className={cn(
                  "h-8 rounded-[2px] focus-visible:z-10 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                  cell(on)
                )}
              />
            ))}
          </div>
        ))}
        <p className="mt-3 text-sm text-muted-foreground">
          Kéo chuột để bật hoặc tắt nhiều ô một lúc.
        </p>
      </div>
    </div>
  )
}
