export const DAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
export type Grid = boolean[][]
// Nhóm ứng dụng có hạn mức riêng (quota.groups); ứng dụng vào nhóm qua apps.group_of ở trang Luật.
export const APP_GROUPS: [string, string][] = [
  ["education", "Học tập"],
  ["entertainment", "Giải trí"],
  ["social", "Mạng xã hội"],
  ["game", "Trò chơi"],
]

/** Where `now` falls in the 7×48 grid in Vietnam time (fixed UTC+7): Monday-first day, half-hour slot. */
export function vnSlot(now: Date): { day: number; slot: number; weekend: boolean } {
  const vn = new Date(now.getTime() + 7 * 3600_000)
  const day = (vn.getUTCDay() + 6) % 7
  return { day, slot: vn.getUTCHours() * 2 + (vn.getUTCMinutes() >= 30 ? 1 : 0), weekend: day >= 5 }
}

export function stringsToGrid(rows: string[]): Grid {
  return Array.from({ length: 7 }, (_, d) => Array.from({ length: 48 }, (_, i) => rows[d]?.[i] === "1"))
}

export function gridToStrings(grid: Grid): string[] {
  return grid.map((r) => r.map((on) => (on ? "1" : "0")).join(""))
}

/** slot 0..47 -> "06:30" */
export const slotLabel = (i: number) => `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`
