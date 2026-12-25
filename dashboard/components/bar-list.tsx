import { appName } from "@/lib/app-names"
import { GROUP_LABEL } from "@/lib/groups"
import { shortDuration } from "@/lib/time"
import type { Report } from "@/lib/types"

type Row = {
  key: string
  name: string
  note?: string
  value: string
  size: number
}

/** Name, value and a thin bar as long as its share of the biggest row. */
function BarList({ rows, empty }: { rows: Row[]; empty: string }) {
  if (!rows.length)
    return <p className="text-sm text-muted-foreground">{empty}</p>
  const max = Math.max(1, ...rows.map((r) => r.size))
  return (
    <ul className="flex flex-col gap-3">
      {rows.map((r) => (
        <li key={r.key}>
          <div className="flex items-baseline justify-between gap-4 text-sm">
            <span className="min-w-0 truncate" title={r.note}>
              {r.name}
            </span>
            <span className="shrink-0 text-muted-foreground tabular-nums">
              {r.value}
            </span>
          </div>
          <div aria-hidden className="mt-1.5 h-1 rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-foreground/60"
              style={{ width: `${Math.max(1, (r.size / max) * 100)}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  )
}

export function AppBars({
  rows,
  empty,
}: {
  rows: Report["top_apps"]
  empty: string
}) {
  return (
    <BarList
      empty={empty}
      rows={rows.map((a) => ({
        key: a.subject,
        name: appName(a.subject),
        note: a.subject,
        value: shortDuration(a.duration_sec),
        size: a.duration_sec,
      }))}
    />
  )
}

export function SiteBars({
  rows,
  empty,
}: {
  rows: Report["top_domains"]
  empty: string
}) {
  return (
    <BarList
      empty={empty}
      rows={rows.map((d) => ({
        key: d.subject,
        name: d.subject,
        value: `${d.count} lần`,
        size: d.count,
      }))}
    />
  )
}

/** Share of the time per group, from what the computer reported (apps and "Hạn chế" sites). */
export function GroupBars({
  rows,
  empty,
}: {
  rows: Report["by_group"]
  empty: string
}) {
  return (
    <BarList
      empty={empty}
      rows={rows.map((g) => ({
        key: g.group,
        name: GROUP_LABEL[g.group] ?? g.group,
        value: `${shortDuration(g.sec)}, ${g.pct}%`,
        size: g.sec,
      }))}
    />
  )
}
