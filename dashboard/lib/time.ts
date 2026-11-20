// API times are naive UTC ISO strings; show them in Vietnam time (UTC+7, no DST).
const VN_MS = 7 * 3600_000
const p2 = (n: number) => String(n).padStart(2, "0")

export function parseUtc(s: string): Date {
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + "Z")
}

export function formatVn(s: string | null | undefined): string {
  if (!s) return "—"
  const d = new Date(parseUtc(s).getTime() + VN_MS)
  return `${p2(d.getUTCDate())}/${p2(d.getUTCMonth() + 1)}/${d.getUTCFullYear()} ${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`
}

export function formatVnDate(s: string): string {
  const d = new Date(parseUtc(s).getTime() + VN_MS)
  return `${p2(d.getUTCDate())}/${p2(d.getUTCMonth() + 1)}`
}

/** "2026-11-10" -> "10/11" */
export function formatDay(day: string): string {
  const [, m, d] = day.split("-")
  return `${d}/${m}`
}

export function formatMinutes(min: number): string {
  const m = Math.round(min)
  if (m < 60) return `${m} phút`
  const h = Math.floor(m / 60)
  return m % 60 ? `${h} giờ ${m % 60} phút` : `${h} giờ`
}

export const formatSeconds = (sec: number) => (sec > 0 && sec < 60 ? "dưới 1 phút" : formatMinutes(sec / 60))

/** Compact Vietnamese duration: 45p, 1g 45p (spaced) or 1g45 (tight, for the weekly strip). */
export function shortDuration(sec: number, tight = false): string {
  const m = Math.floor(sec / 60)
  if (m < 60) return `${m}p`
  const h = Math.floor(m / 60)
  const r = m % 60
  if (tight) return `${h}g${String(r).padStart(2, "0")}`
  return r ? `${h}g ${r}p` : `${h}g`
}
