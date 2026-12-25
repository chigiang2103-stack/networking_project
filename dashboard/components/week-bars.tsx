import { formatDay, shortDuration } from "@/lib/time"
import type { Report } from "@/lib/types"
import { cn } from "@/lib/utils"

const WEEKDAY = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
const weekday = (day: string) =>
  WEEKDAY[(new Date(`${day}T00:00:00Z`).getUTCDay() + 6) % 7]

/** Minutes per day for the last 7 days; today leads, the other days stay grey. */
export function WeekBars({ days }: { days: Report["days"] }) {
  const max = Math.max(3600, ...days.map((d) => d.used_sec))
  const last = days.length - 1
  return (
    <>
      <div aria-hidden className="grid grid-cols-7 gap-2 sm:gap-4">
        {days.map((d, i) => (
          <div key={d.day} className="flex min-w-0 flex-col items-center">
            <div className="flex h-48 w-full flex-col items-center justify-end gap-2 border-b">
              <span
                className={cn(
                  "text-xs whitespace-nowrap tabular-nums",
                  i === last ? "font-semibold" : "text-muted-foreground"
                )}
              >
                {shortDuration(d.used_sec)}
              </span>
              <span
                className={cn(
                  "w-full max-w-12 rounded-t-sm",
                  i === last ? "bg-foreground" : "bg-foreground/20"
                )}
                style={{ height: `${Math.max(1, (d.used_sec / max) * 82)}%` }}
              />
            </div>
            <span
              className={cn(
                "mt-2 text-xs",
                i === last ? "font-semibold" : "text-muted-foreground"
              )}
            >
              {weekday(d.day)}
            </span>
            <span className="text-xs text-muted-foreground tabular-nums">
              {formatDay(d.day)}
            </span>
          </div>
        ))}
      </div>
      {/* a table ignores sr-only's 1px box, so the wrapper hides it */}
      <div className="sr-only">
        <table>
          <caption>Thời gian dùng máy 7 ngày qua</caption>
          <tbody>
            {days.map((d) => (
              <tr key={d.day}>
                <th scope="row">{formatDay(d.day)}</th>
                <td>{shortDuration(d.used_sec)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
