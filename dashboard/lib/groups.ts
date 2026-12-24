import type { Category, GroupWindow } from "./types"

/** The four groups that can have a daily budget, a time window and a "Hạn chế" web level. */
export const GROUP_LABEL: Record<string, string> = {
  education: "Học tập",
  entertainment: "Giải trí",
  social: "Mạng xã hội",
  game: "Trò chơi",
  other: "Khác",
}

/** Web content groups, in the order the parent sees them. */
export const CATEGORIES: [Category, string][] = [
  ["education", "Học tập"],
  ["entertainment", "Giải trí"],
  ["social", "Mạng xã hội"],
  ["game", "Trò chơi"],
  ["inappropriate", "Nội dung không phù hợp"],
  ["uncategorized", "Chưa phân loại"],
  ["vpn_proxy", "VPN và proxy (né bộ lọc)"],
]

const DAY = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

/** "0000011" → "T7–CN", "1111111" → "Cả tuần", "1111100" → "T2–T6", else a list. */
export function daysText(days: string): string {
  if (days === "1111111") return "Cả tuần"
  const on = [...days].map((c, i) => (c === "1" ? i : -1)).filter((i) => i >= 0)
  if (on.length === 0) return "Không ngày nào"
  const run = on.every((d, i) => i === 0 || d === on[i - 1] + 1)
  return run && on.length > 1
    ? `${DAY[on[0]]}–${DAY[on.at(-1)!]}`
    : on.map((i) => DAY[i]).join(", ")
}

export function windowText(w: GroupWindow): string {
  return `${daysText(w.days)}, ${w.start}–${w.end}`
}

/** Vietnam local time (fixed UTC+7) as weekday Mon=0 and "HH:MM". */
export function vnNow(now: Date): { day: number; hhmm: string } {
  const vn = new Date(now.getTime() + 7 * 3600_000)
  const hhmm = `${String(vn.getUTCHours()).padStart(2, "0")}:${String(vn.getUTCMinutes()).padStart(2, "0")}`
  return { day: (vn.getUTCDay() + 6) % 7, hhmm }
}

export function inWindow(w: GroupWindow, now: Date): boolean {
  const { day, hhmm } = vnNow(now)
  return w.days[day] === "1" && w.start <= hhmm && hhmm < w.end
}

export type GroupState = {
  group: string
  label: string
  tone: "open" | "low" | "closed"
  text: string
  rule: string
}

/** Same rules the computer applies: window closed → "Ngoài giờ"; budget left → "Còn Xp"; else open. */
export function groupStates(
  budgets: Record<string, number | null>,
  windows: Record<string, GroupWindow> | undefined,
  usedSec: Record<string, number>,
  now: Date
): GroupState[] {
  const keys = Object.keys(GROUP_LABEL).filter(
    (g) => g !== "other" && (budgets[g] != null || windows?.[g])
  )
  return keys.map((g) => {
    const w = windows?.[g]
    const budget = budgets[g]
    const rule = [
      w ? windowText(w) : null,
      budget != null ? `tối đa ${budget} phút/ngày` : null,
    ]
      .filter(Boolean)
      .join(", ")
    const label = GROUP_LABEL[g]
    if (w && !inWindow(w, now))
      return { group: g, label, tone: "closed", text: "Ngoài giờ", rule }
    if (budget != null) {
      const left = Math.max(0, budget - Math.floor((usedSec[g] ?? 0) / 60))
      return {
        group: g,
        label,
        tone: left === 0 ? "closed" : left <= 15 ? "low" : "open",
        text: left === 0 ? "Hết giờ" : `Còn ${left}p`,
        rule,
      }
    }
    return { group: g, label, tone: "open", text: "Đang mở", rule }
  })
}
