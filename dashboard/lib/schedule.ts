export const DAYS = [
  "Thứ 2",
  "Thứ 3",
  "Thứ 4",
  "Thứ 5",
  "Thứ 6",
  "Thứ 7",
  "Chủ nhật",
]
export type Grid = boolean[][]

/** Where `now` falls in the 7×48 grid in Vietnam time (fixed UTC+7): Monday-first day, half-hour slot. */
export function vnSlot(now: Date): {
  day: number
  slot: number
  weekend: boolean
} {
  const vn = new Date(now.getTime() + 7 * 3600_000)
  const day = (vn.getUTCDay() + 6) % 7
  return {
    day,
    slot: vn.getUTCHours() * 2 + (vn.getUTCMinutes() >= 30 ? 1 : 0),
    weekend: day >= 5,
  }
}

export function stringsToGrid(rows: string[]): Grid {
  return Array.from({ length: 7 }, (_, d) =>
    Array.from({ length: 48 }, (_, i) => rows[d]?.[i] === "1")
  )
}

export function gridToStrings(grid: Grid): string[] {
  return grid.map((r) => r.map((on) => (on ? "1" : "0")).join(""))
}

/** slot 0..47 -> "06:30" */
export const slotLabel = (i: number) =>
  `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`

/** Minutes since midnight in Vietnam (fixed UTC+7). */
export const vnMinute = (now: Date) =>
  Math.floor(now.getTime() / 60_000 + 7 * 60) % 1440

export type DayState =
  | { kind: "open"; minutes: number; until: string } // usable now; minutes = what is really left today
  | { kind: "wait"; minutes: number; opens: string } // outside the schedule, opens again later today
  | { kind: "over" } // no allowed hours left today
  | { kind: "spent" } // the daily minutes are used up

/** What the computer will really allow for the rest of today: the smaller of quota left and schedule left.
 *  leftSec null = the parent lifted today's limit. */
export function dayState(
  row: string,
  minute: number,
  leftSec: number | null
): DayState {
  const slot = Math.floor(minute / 30)
  const open = row[slot] === "1"
  const later = [...row.slice(slot + 1)].filter((c) => c === "1").length
  const scheduled = later * 30 + (open ? 30 - (minute % 30) : 0)
  if (scheduled === 0) return { kind: "over" }
  if (leftSec === 0) return { kind: "spent" }
  const minutes = Math.min(
    scheduled,
    leftSec === null ? Infinity : Math.max(1, Math.floor(leftSec / 60))
  )
  const edge = row.indexOf(open ? "0" : "1", slot + 1)
  const at = edge < 0 ? "24:00" : slotLabel(edge)
  return open
    ? { kind: "open", minutes, until: at }
    : { kind: "wait", minutes, opens: at }
}

/** Allowed half-hours merged into [start, end) runs. */
export function runs(row: string): [number, number][] {
  return [...row.matchAll(/1+/g)].map((m) => [m.index, m.index + m[0].length])
}
