const LABELS: Record<string, string> = {
  "policy.update": "Sửa chính sách",
  "device.revoke": "Gỡ thiết bị",
  "command.lock_now": "Khóa máy ngay",
  "command.unlock": "Mở khóa máy",
  "command.add_minutes": "Cho thêm giờ",
  "request.resolve": "Xử lý yêu cầu của trẻ",
  "child.data_wipe": "Xóa dữ liệu của trẻ",
  uninstall: "Gỡ cài đặt ứng dụng",
  clock_tamper: "Phát hiện chỉnh đồng hồ",
  policy_fallback: "Dùng chính sách mặc định",
  tray_missing: "Thiếu biểu tượng khay hệ thống",
  safe_mode_boot: "Máy khởi động chế độ an toàn",
  dns_reset: "Cài lại DNS",
}
export const actionLabel = (a: string) => LABELS[a] ?? a

export function actorLabel(actor: string): string {
  if (actor.startsWith("parent:")) return "Phụ huynh"
  if (actor.startsWith("device:")) return "Máy của trẻ"
  if (actor === "system") return "Hệ thống"
  return actor
}

const short = (v: unknown) => {
  const s = typeof v === "string" ? v : JSON.stringify(v)
  return s === undefined ? "—" : s.length > 160 ? s.slice(0, 157) + "…" : s
}

/** Lines "field: old → new" for fields that differ; falls back to whole values. */
export function diffLines(oldV: unknown, newV: unknown): string[] {
  const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v)
  if (isObj(oldV) && isObj(newV)) {
    const lines: string[] = []
    for (const k of new Set([...Object.keys(oldV), ...Object.keys(newV)])) {
      if (["version", "issued_at", "author", "schema", "child_id", "expires_after_days"].includes(k)) continue
      if (JSON.stringify(oldV[k]) !== JSON.stringify(newV[k])) lines.push(`${k}: ${short(oldV[k])} → ${short(newV[k])}`)
    }
    return lines
  }
  if (oldV == null && newV == null) return []
  return [`${short(oldV)} → ${short(newV)}`]
}
