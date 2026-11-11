// Same pattern as the server's Domain type. Rejects URLs, paths, ports.
const DOMAIN_RE = /^(?=.{1,253}$)([a-z0-9-]{1,63}\.)+[a-z]{2,63}$/

export function normalizeDomain(input: string): { ok: true; value: string } | { ok: false; error: string } {
  const v = input.trim().toLowerCase()
  if (!v) return { ok: false, error: "Hãy nhập tên miền" }
  if (/[/:?#@\s]/.test(v)) return { ok: false, error: "Chỉ nhập tên miền (ví dụ: ten-trang.vn), không nhập địa chỉ đầy đủ" }
  if (!DOMAIN_RE.test(v)) return { ok: false, error: "Tên miền chưa đúng định dạng" }
  return { ok: true, value: v }
}

export const isSha256 = (s: string) => /^[0-9a-fA-F]{64}$/.test(s)
