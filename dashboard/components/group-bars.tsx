import { GROUP_LABEL } from "@/lib/groups"
import { shortDuration } from "@/lib/time"
import type { Report } from "@/lib/types"

// study leads in the accent; the rest are ink steps, so they stay apart whatever accent the parent picks
const ink = (a: number) => `rgba(var(--ink-rgb, 120, 120, 120), ${a})`
const COLOR: Record<string, string> = { education: "var(--g-accent, var(--brand))", entertainment: ink(0.85), social: ink(0.65), game: ink(0.5), other: ink(0.3) }

/** Share of screen time per group, from what the computer reported (apps + "Hạn chế" sites). */
export function GroupBars({ rows }: { rows: Report["by_group"] }) {
  if (!rows.length) return <p className="text-sm text-muted-foreground">Chưa có dữ liệu theo nhóm. Xếp ứng dụng vào nhóm ở mục Ứng dụng &amp; Khung giờ.</p>
  return (
    <ul className="flex flex-col gap-3">
      {rows.map((g) => (
        <li key={g.group}>
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className="font-medium">{GROUP_LABEL[g.group] ?? g.group}</span>
            <span className="text-muted-foreground tabular-nums">
              {shortDuration(g.sec)} · <b className="text-foreground">{g.pct}%</b>
            </span>
          </div>
          <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-muted" aria-hidden>
            <div className="h-full rounded-full" style={{ width: `${Math.max(2, g.pct)}%`, background: COLOR[g.group] ?? COLOR.other }} />
          </div>
        </li>
      ))}
    </ul>
  )
}
