export const DAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
export type Grid = boolean[][]
// Nhóm ứng dụng có hạn mức riêng (quota.groups); ứng dụng vào nhóm qua apps.group_of ở trang Luật.
export const APP_GROUPS: [string, string][] = [
  ["education", "Học tập"],
  ["entertainment", "Giải trí"],
  ["social", "Mạng xã hội"],
  ["game", "Trò chơi"],
]

export function stringsToGrid(rows: string[]): Grid {
  return Array.from({ length: 7 }, (_, d) => Array.from({ length: 48 }, (_, i) => rows[d]?.[i] === "1"))
}

export function gridToStrings(grid: Grid): string[] {
  return grid.map((r) => r.map((on) => (on ? "1" : "0")).join(""))
}

/** slot 0..47 -> "06:30" */
export const slotLabel = (i: number) => `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`
