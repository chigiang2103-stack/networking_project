"use client"

import { useEffect, useRef, useState } from "react"
import { useTheme } from "next-themes"
import { DayStrip, StripKey } from "@/components/day-strip"
import { Mascot } from "@/components/kid"
import { kidFont } from "@/lib/kid-font"
import { dayState } from "@/lib/schedule"
import { formatMinutes } from "@/lib/time"
import { cn } from "@/lib/utils"

// an example day: 06:30–07:00 and 16:00–20:00 allowed, 90 minutes in all
const ROW =
  "0".repeat(13) + "1" + "0".repeat(18) + "1".repeat(8) + "0".repeat(8)
const USE: Record<number, number> = {
  32: 900,
  33: 1800,
  35: 600,
  38: 1500,
  39: 600,
}
const LIMIT = 90 * 60
const MORNING = 7 * 60
const AFTERNOON = 17 * 60 + 42 // where the day stops in Sáng
const NIGHT = 21 * 60 + 30 // and in Tối

const SKY: [minute: number, rgb: [number, number, number]][] = [
  [0, [27, 33, 56]],
  [330, [27, 33, 56]],
  [400, [243, 217, 196]],
  [500, [214, 232, 242]],
  [940, [214, 232, 242]],
  [1062, [247, 222, 184]],
  [1110, [232, 178, 143]],
  [1170, [92, 82, 118]],
  [1230, [31, 37, 64]],
  [1440, [27, 33, 56]],
]
const between = (v: number, a: number, b: number) =>
  Math.min(1, Math.max(0, (v - a) / (b - a)))

function skyAt(minute: number) {
  const i = SKY.findIndex(([m]) => m > minute)
  const [[a, from], [b, to]] = [SKY[i - 1], SKY[i]]
  const k = between(minute, a, b)
  return `rgb(${from.map((c, j) => Math.round(c + (to[j] - c) * k)).join(" ")})`
}

/** Walks from the morning to `to`, then stops; a new `to` (another theme) walks on from where it stands. */
function useWalk(to: number | null) {
  const [minute, setMinute] = useState(MORNING)
  const at = useRef(MORNING)
  useEffect(() => {
    if (to === null) return
    const from = at.current
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches
    const ms = still ? 0 : Math.min(7000, Math.abs(to - from) * 12)
    let start = 0
    let id = requestAnimationFrame(function step(t) {
      start ||= t
      const k = ms ? Math.min(1, (t - start) / ms) : 1
      const eased = k < 0.5 ? 2 * k * k : 1 - (2 - 2 * k) ** 2 / 2
      at.current = Math.round(from + (to - from) * eased)
      setMinute(at.current)
      if (k < 1) id = requestAnimationFrame(step)
    })
    return () => cancelAnimationFrame(id)
  }, [to])
  return minute
}

/** One example day for people who have not signed in yet: Cú Ốc walks along the strip every page uses.
 *  Sáng stops in the afternoon; Tối walks on into the night, where the computer rests and so does the owl. */
export function LoginScene({ className }: { className?: string }) {
  const { resolvedTheme } = useTheme()
  const to = !resolvedTheme
    ? null // only the browser knows the theme
    : resolvedTheme === "dark"
      ? NIGHT
      : AFTERNOON
  const minute = useWalk(to)
  const walking = minute !== to

  const use = Array.from({ length: 48 }, (_, i) =>
    Math.max(0, Math.min(USE[i] ?? 0, (minute - i * 30) * 60))
  )
  const used = use.reduce((a, b) => a + b, 0)
  const s = dayState(ROW, minute, LIMIT - used)
  const [title, detail] =
    s.kind === "open"
      ? [
          `Còn ${formatMinutes(s.minutes)}`,
          `Đang trong giờ dùng máy, đến ${s.until}`,
        ]
      : s.kind === "wait"
        ? [`Mở lại lúc ${s.opens}`, "Đang ngoài giờ dùng máy"]
        : s.kind === "over"
          ? ["Máy nghỉ rồi", "Mai máy mở lại lúc 06:30"]
          : ["Đã dùng hết hôm nay", "Mai máy mở lại lúc 06:30"]
  // always one line, so the scene never jumps while the owl walks
  const spent = `đã dùng ${Math.floor(used / 60)} trong ${LIMIT / 60} phút`

  return (
    <section
      aria-label="Ví dụ một ngày dùng máy"
      className={cn(kidFont.variable, className)}
    >
      <p className="sr-only">
        Bé 9 tuổi được dùng máy từ 16:00 đến 20:00, mỗi ngày 90 phút. Bố mẹ và
        con cùng xem được số phút đã dùng và số phút còn lại.
      </p>
      <div aria-hidden className="flex flex-col">
        <div className="mt-6 max-lg:order-last lg:mt-0">
          <p className="text-sm text-muted-foreground">
            Ví dụ một ngày của bé 9 tuổi
          </p>
          <p className="mt-2 text-2xl font-semibold tracking-[-0.02em] tabular-nums lg:text-4xl">
            {title}
          </p>
          <p className="mt-1 text-sm text-muted-foreground tabular-nums lg:mt-2 lg:text-base">
            {detail}
          </p>
        </div>

        <div className="relative pt-20 lg:mt-6 lg:pt-36">
          <Sky minute={minute} />
          <DayStrip
            row={ROW}
            use={use}
            minute={minute}
            marker={
              <span className={cn("block lg:-mt-6", walking && "owl-walk")}>
                <Mascot
                  asleep={!walking && s.kind !== "open"}
                  className="size-14 lg:size-20"
                />
              </span>
            }
          />
        </div>
        <div className="mt-4">
          <StripKey who="bé" />
        </div>

        <div className="mt-8 hidden gap-4 lg:grid lg:grid-cols-2">
          <Seen who="Bố mẹ thấy" line={`Bé ${spent}`} used={used}>
            Khóa máy, thêm giờ hoặc đổi luật từ xa
          </Seen>
          <Seen who="Con thấy" line={`Em ${spent}`} used={used} kid>
            Xin thêm giờ, báo trang bị chặn nhầm
          </Seen>
        </div>
      </div>
    </section>
  )
}

/** The same number on both screens: nothing here is done behind the child's back (NT5). */
function Seen({
  who,
  line,
  used,
  kid,
  children,
}: {
  who: string
  line: string
  used: number
  kid?: boolean
  children: React.ReactNode
}) {
  return (
    <div className="rounded-xl border bg-card p-4">
      <p className="text-sm text-muted-foreground">{who}</p>
      <p
        className={cn(
          "mt-1 text-base font-semibold tabular-nums",
          kid && "font-kid"
        )}
      >
        {line}
      </p>
      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-muted">
        <div
          className="h-full origin-left bg-brand"
          style={{ transform: `scaleX(${used / LIMIT})` }}
        />
      </div>
      <p className="mt-3 text-sm text-muted-foreground">{children}</p>
    </div>
  )
}

const STARS = [
  [8, 24],
  [17, 52],
  [38, 18],
  [47, 46],
  [58, 26],
  [69, 54],
  [78, 20],
] // % from the left, % from the top

/** Flat sky above the strip: the sun crosses it by day, the moon and the windows come out at night. */
function Sky({ minute }: { minute: number }) {
  const sky = skyAt(minute)
  const day = between(minute, 340, 1130)
  const night = between(minute, 1130, 1230)
  return (
    <div
      className="absolute inset-x-0 top-0 bottom-24 overflow-hidden rounded-t-xl"
      style={{ backgroundColor: sky }}
    >
      {STARS.map(([x, y]) => (
        <span
          key={x}
          className="absolute size-1 rounded-full bg-[#e7eaf6]"
          style={{ left: `${x}%`, top: `${y}%`, opacity: night * 0.8 }}
        />
      ))}
      <span
        className="absolute size-10 -translate-1/2 rounded-full bg-[#eeb03c] lg:size-14"
        style={{
          left: `${6 + day * 86}%`,
          top: `${92 - Math.sin(day * Math.PI) * 62}%`,
          opacity: 1 - night,
        }}
      />
      <svg
        viewBox="0 0 24 24"
        className="absolute left-[24%] size-10 lg:size-14"
        style={{ top: `${60 - night * 44}%`, opacity: night }}
      >
        <path
          d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z"
          fill="#e7eaf6"
        />
      </svg>
      <svg
        viewBox="0 0 680 72"
        preserveAspectRatio="xMidYMax slice"
        className="absolute inset-x-0 bottom-2 h-12 w-full lg:h-18"
      >
        <path
          d="M0 72V48l34-22 34 22v-8h52v-14h44v24l30-20 30 20v6h40V20h58v26h34l28-18 28 18v-10h48v-16h50v30l32-22 32 22v-4h46V24h30v18h30v30Z"
          fill={`color-mix(in srgb, ${sky}, #0c1020 ${14 + night * 36}%)`}
        />
        <path
          d="M28 48h10v10H28zM132 38h8v8h-8zM148 38h8v8h-8zM190 46h10v10h-10zM276 32h9v9h-9zM293 32h9v9h-9zM276 50h9v9h-9zM374 44h10v10h-10zM466 32h8v8h-8zM482 32h8v8h-8zM532 44h10v10h-10zM612 36h9v9h-9z"
          fill="#f6cf78"
          opacity={night}
        />
      </svg>
      <span
        className="absolute top-3 right-4 text-sm font-semibold tabular-nums"
        style={{ color: minute > 1125 ? "#e7eaf6" : "#1a1a1b" }}
      >
        {String(Math.floor(minute / 60)).padStart(2, "0")}:
        {String(minute % 60).padStart(2, "0")}
      </span>
    </div>
  )
}
