import { runs, slotLabel } from "@/lib/schedule"
import { cn } from "@/lib/utils"

const pct = (slot: number) => `${(slot / 48) * 100}%`
const clock = (minute: number) =>
  `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(minute % 60).padStart(2, "0")}`

/** OGK's one picture of a day, the same for parents and child: 24 hours left to right, soft green where the
 *  computer may be used, solid green columns for the minutes really used, and a line at the present minute.
 *  Decorative: every caller says the same thing in words. */
export function DayStrip({
  row,
  use,
  minute,
  size = "lg",
  marker,
}: {
  row: string
  use?: number[] // seconds used in each half hour
  minute?: number // minutes since midnight
  size?: "sm" | "lg"
  marker?: React.ReactNode // stands on the present minute instead of the clock label
}) {
  const lg = size === "lg"
  return (
    <div
      aria-hidden
      className={cn("relative", lg && (marker ? "pt-14" : "pt-8"))}
    >
      <div className={cn("relative", lg ? "h-20" : "h-7")}>
        <div className="absolute inset-0 overflow-hidden rounded-md bg-muted">
          {runs(row).map(([a, b]) => (
            <span
              key={a}
              className="absolute inset-y-0 border-b-2 border-brand bg-brand-soft"
              style={{ left: pct(a), width: pct(b - a) }}
            >
              {lg && b - a >= 10 && (
                <span className="absolute top-2 left-2 text-xs font-medium whitespace-nowrap">
                  {slotLabel(a)} đến {b === 48 ? "24:00" : slotLabel(b)}
                </span>
              )}
            </span>
          ))}
          {use?.map(
            (sec, i) =>
              sec > 0 && (
                <span
                  key={i}
                  className="absolute bottom-0 rounded-t-[2px] bg-brand"
                  style={{
                    left: `calc(${pct(i)} + 1px)`,
                    width: `calc(${pct(1)} - 2px)`,
                    height: `${Math.max(8, (sec / 1800) * (lg ? 60 : 90))}%`,
                  }}
                />
              )
          )}
          {lg &&
            [6, 12, 18].map((h) => (
              <span
                key={h}
                className="absolute inset-y-0 w-px bg-border"
                style={{ left: pct(h * 2) }}
              />
            ))}
        </div>
        {minute !== undefined && (
          <span
            className={cn(
              "absolute w-0.5 -translate-x-1/2 bg-foreground",
              lg ? "-top-2 bottom-0" : "-inset-y-1"
            )}
            style={{ left: `${(minute / 1440) * 100}%` }}
          />
        )}
      </div>
      {lg && minute !== undefined && (
        // clamped so the label never leaves the strip early or late in the day
        <span
          className="absolute top-0 -translate-x-1/2"
          style={{
            left: `clamp(1.5rem, ${(minute / 1440) * 100}%, calc(100% - 1.5rem))`,
          }}
        >
          {marker ?? (
            <span className="text-sm font-semibold tabular-nums">
              {clock(minute)}
            </span>
          )}
        </span>
      )}
      {lg && (
        <div className="relative mt-2 h-4 text-xs text-muted-foreground tabular-nums">
          {[0, 6, 12, 18, 24].map((h) => (
            <span
              key={h}
              className={cn(
                "absolute",
                h === 0 ? "left-0" : h === 24 ? "right-0" : "-translate-x-1/2"
              )}
              style={h > 0 && h < 24 ? { left: pct(h * 2) } : undefined}
            >
              {h} giờ
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

/** What the colours of the strip mean. */
export function StripKey({ who }: { who: string }) {
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
      <li className="flex items-center gap-2">
        <span className="h-3 w-4 rounded-[2px] border-b-2 border-brand bg-brand-soft" />
        Giờ được dùng máy
      </li>
      <li className="flex items-center gap-2">
        <span className="h-3 w-1.5 rounded-t-[2px] bg-brand" />
        Lúc {who} đã dùng
      </li>
    </ul>
  )
}
