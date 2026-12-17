const LABELS: Record<string, string> = {
  "policy.update": "Sửa chính sách",
  "device.enroll": "Ghép đôi thiết bị mới",
  "device.refresh_reuse": "Phát hiện dùng lại mã đăng nhập thiết bị cũ",
  "child.delete": "Xóa hồ sơ của trẻ",
  "device.revoke": "Gỡ thiết bị",
  "command.lock_now": "Khóa máy ngay",
  "command.unlock": "Mở khóa máy",
  "command.add_minutes": "Cho thêm giờ",
  "command.take_break": "Cho nghỉ giải lao",
  "command.lift_limit": "Bỏ giới hạn thời gian hôm nay",
  "child.consent": "Con xác nhận đã hiểu và đồng ý dùng OGK",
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
  if (actor.startsWith("child:")) return "Con"
  if (actor === "system") return "Hệ thống"
  return actor
}

const short = (v: unknown) => {
  if (v === null || v === undefined) return "—"
  const s = typeof v === "string" ? v : JSON.stringify(v)
  return s.length > 160 ? s.slice(0, 157) + "…" : s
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

const SYSTEM_KEYS = ["version", "issued_at", "author", "schema", "child_id", "expires_after_days"]

/** Plain-language sentence about an audit item, for the child. */
export function kidSentence(a: { action: string; actor: string; old: unknown; new: unknown }): string {
  const who = a.actor.startsWith("parent:") ? "Bố/Mẹ" : a.actor.startsWith("child:") ? "Em" : "Ứng dụng OGK"
  if (a.action === "policy.update") {
    const o = (a.old ?? {}) as Record<string, unknown>
    const n = (a.new ?? {}) as Record<string, unknown>
    const names: Record<string, string> = { quota: "thời gian dùng máy", schedule: "giờ được dùng máy", apps: "luật về ứng dụng", domains: "các trang web bị chặn" }
    const changed = Object.keys(names).filter((k) => !SYSTEM_KEYS.includes(k) && JSON.stringify(o[k]) !== JSON.stringify(n[k]))
    return `${who} đã đổi ${changed.length ? changed.map((k) => names[k]).join(", ") : "luật dùng máy"}`
  }
  const m: Record<string, string> = {
    "device.enroll": "đã ghép đôi một máy mới",
    "child.delete": "đã xóa hồ sơ của em",
    "command.lock_now": "đã khóa máy",
    "command.unlock": "đã mở khóa máy",
    "command.add_minutes": "đã cho em thêm giờ",
    "command.take_break": "đã cho em nghỉ giải lao",
    "command.lift_limit": "đã bỏ giới hạn thời gian hôm nay",
    "child.consent": "đã đọc và đồng ý dùng OGK",
    "device.revoke": "đã gỡ một máy khỏi OGK",
    "request.resolve": "đã trả lời yêu cầu của em",
    "child.data_wipe": "đã xóa dữ liệu dùng máy của em",
  }
  return m[a.action] ? `${who} ${m[a.action]}` : `${who}: ${actionLabel(a.action).toLowerCase()}`
}
