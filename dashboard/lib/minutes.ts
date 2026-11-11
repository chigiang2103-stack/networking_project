/** Parse a minutes input; empty or out-of-range gives a Vietnamese error instead of sending 0. */
export function parseMinutes(text: string, min: number, max: number): { ok: true; value: number } | { ok: false; error: string } {
  const t = text.trim()
  const n = Number(t)
  if (t === "" || !Number.isInteger(n) || n < min || n > max) return { ok: false, error: `Số phút phải từ ${min} đến ${max}` }
  return { ok: true, value: n }
}
