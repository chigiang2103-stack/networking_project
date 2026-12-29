import { CATEGORIES, GROUP_LABEL, windowText } from "./groups"
import { DAYS, runs, slotLabel } from "./schedule"
import type { Category, GroupWindow, PolicyInput } from "./types"

const LABELS: Record<string, string> = {
  "policy.update": "Sửa luật",
  "device.enroll": "Ghép đôi thiết bị mới",
  "device.refresh_reuse": "Phát hiện dùng lại mã đăng nhập thiết bị cũ",
  "child.delete": "Xóa hồ sơ của bé",
  "device.revoke": "Gỡ thiết bị",
  "command.lock_now": "Khóa máy ngay",
  "command.unlock": "Mở khóa máy",
  "command.add_minutes": "Cho thêm giờ",
  "command.take_break": "Cho nghỉ giải lao",
  "command.lift_limit": "Bỏ giới hạn thời gian hôm nay",
  "child.consent": "Bé đồng ý dùng OGK",
  "request.resolve": "Trả lời yêu cầu của bé",
  "task.create": "Giao nhiệm vụ",
  "task.done": "Bé báo làm xong nhiệm vụ",
  "task.return": "Nhờ bé làm lại nhiệm vụ",
  "task.approve": "Xác nhận nhiệm vụ, thưởng thêm giờ",
  "task.delete": "Xóa nhiệm vụ",
  "child.data_wipe": "Xóa dữ liệu của bé",
  uninstall: "Gỡ cài đặt ứng dụng",
  uninstall_denied: "Nhập sai mật khẩu gỡ cài đặt",
  clock_tamper: "Phát hiện chỉnh đồng hồ",
  policy_fallback: "Dùng luật mặc định",
  tray_missing: "Tạm ngưng kiểm soát vì không giữ được biểu tượng OGK",
  safe_mode_boot: "Máy khởi động chế độ an toàn",
  dns_reset: "Cài lại DNS",
}
export const actionLabel = (a: string) => LABELS[a] ?? a

export function actorLabel(actor: string): string {
  if (actor.startsWith("parent:")) return "Phụ huynh"
  if (actor.startsWith("device:")) return "Máy của bé"
  if (actor.startsWith("child:")) return "Con"
  if (actor === "system") return "Hệ thống"
  return actor
}

const FIELD: Record<string, string> = {
  status: "Trả lời",
  type: "Loại",
  name: "Tên máy",
  minutes: "Số phút",
  guardian_confirmed: "Xác nhận là người giám hộ",
  title: "Việc cần làm",
  kind: "Loại",
  // how many rows a data wipe deleted
  events: "Sự kiện",
  requests: "Yêu cầu",
  tasks: "Nhiệm vụ",
  daily_usage: "Bản ghi giờ dùng",
}
const VALUE: Record<string, string> = {
  approved: "đồng ý",
  denied: "từ chối",
  more_time: "xin thêm giờ",
  wrong_block: "báo chặn nhầm",
  chore: "việc nhà",
  study: "bài tập",
  other: "việc khác",
  true: "có",
  false: "không",
}
const isObj = (v: unknown): v is Record<string, unknown> =>
  !!v && typeof v === "object" && !Array.isArray(v)
const short = (v: unknown) => {
  const s = typeof v === "string" ? v : JSON.stringify(v)
  return VALUE[s] ?? (s.length > 160 ? s.slice(0, 157) + "…" : s)
}

/** Readable lines about what an audit item changed. */
export function diffLines(oldV: unknown, newV: unknown): string[] {
  if (isObj(oldV) && isObj(newV) && "quota" in oldV && "quota" in newV)
    return policyLines(
      oldV as unknown as PolicyInput,
      newV as unknown as PolicyInput
    )
  const item = newV ?? oldV // something deleted only has an old value
  if (isObj(item))
    return Object.entries(item).map(([k, v]) => `${FIELD[k] ?? k}: ${short(v)}`)
  return item == null ? [] : [short(item)]
}

function policyLines(o: PolicyInput, n: PolicyInput): string[] {
  const lines: string[] = []
  const change = (label: string, a: string, b: string) => {
    if (a !== b) lines.push(`${label}: ${a} → ${b}`)
  }
  const list = (label: string, a: string[], b: string[]) => {
    const added = b.filter((x) => !a.includes(x))
    const gone = a.filter((x) => !b.includes(x))
    if (added.length) lines.push(`${label}: thêm ${added.join(", ")}`)
    if (gone.length) lines.push(`${label}: bỏ ${gone.join(", ")}`)
  }
  const keys = (a: object = {}, b: object = {}) => [
    ...new Set([...Object.keys(a), ...Object.keys(b)]),
  ]
  const minutes = (m?: number | null) =>
    m == null ? "không giới hạn" : `${m} phút`
  const onOff = (v: boolean) => (v ? "bật" : "tắt")
  const hours = (row = "") =>
    runs(row)
      .map(([a, b]) => `${slotLabel(a)}–${b === 48 ? "24:00" : slotLabel(b)}`)
      .join(", ") || "không giờ nào"
  const names = (rules: { name: string }[] = []) => rules.map((r) => r.name)
  const level = (d: PolicyInput["domains"], c: Category) =>
    d.block_categories.includes(c)
      ? "chặn"
      : d.limit_categories?.includes(c) // absent in policies saved by the first version
        ? "hạn chế"
        : "cho phép"

  change(
    "Hạn mức ngày thường",
    minutes(o.quota.weekday_min),
    minutes(n.quota.weekday_min)
  )
  change(
    "Hạn mức cuối tuần",
    minutes(o.quota.weekend_min),
    minutes(n.quota.weekend_min)
  )
  for (const g of keys(o.quota.groups, n.quota.groups))
    change(
      `Tối đa mỗi ngày, ${GROUP_LABEL[g] ?? g}`,
      minutes(o.quota.groups[g]),
      minutes(n.quota.groups[g])
    )
  for (const g of keys(o.quota.windows, n.quota.windows)) {
    const text = (w?: GroupWindow) => (w ? windowText(w) : "cả ngày")
    change(
      `Khung giờ, ${GROUP_LABEL[g] ?? g}`,
      text(o.quota.windows?.[g]),
      text(n.quota.windows?.[g])
    )
  }
  change(
    "Nhắc nghỉ mắt",
    onOff(o.quota.eye_break ?? true),
    onOff(n.quota.eye_break ?? true)
  )
  DAYS.forEach((d, i) =>
    change(`Giờ dùng máy, ${d}`, hours(o.schedule[i]), hours(n.schedule[i]))
  )
  list("Ứng dụng bị chặn", names(o.apps.block), names(n.apps.block))
  list("Ứng dụng luôn cho phép", names(o.apps.allow), names(n.apps.allow))
  for (const app of keys(o.apps.group_of, n.apps.group_of)) {
    const text = (g?: string) => (g ? (GROUP_LABEL[g] ?? g) : "không nhóm")
    change(
      `Nhóm của ${app}`,
      text(o.apps.group_of[app]),
      text(n.apps.group_of[app])
    )
  }
  list("Tên miền bị chặn", o.domains.block, n.domains.block)
  list("Tên miền luôn cho phép", o.domains.allow, n.domains.allow)
  for (const [c, label] of CATEGORIES)
    change(`Trang web, ${label}`, level(o.domains, c), level(n.domains, c))
  change("SafeSearch", onOff(o.domains.safesearch), onOff(n.domains.safesearch))
  change("Chặn DoH", onOff(o.domains.block_doh), onOff(n.domains.block_doh))
  return lines
}

const TARGET: Record<string, string> = {
  policy: "luật phiên bản",
  device: "máy số",
  request: "yêu cầu số",
  task: "nhiệm vụ số",
  child: "hồ sơ số",
}
/** "policy v2" → "luật phiên bản 2", "device:1" → "máy số 1" */
export const targetLabel = (t: string) =>
  t.replace(
    /^(policy|device|request|task|child)(?: v|:)(?=\d)/,
    (_, k) => `${TARGET[k]} `
  )

const SYSTEM_KEYS = [
  "version",
  "issued_at",
  "author",
  "schema",
  "child_id",
  "expires_after_days",
]

/** A policy as the child is told about it. Fields an older version did not save count as their default. */
function parts(policy: unknown): Record<string, unknown> {
  const p = (policy ?? {}) as Partial<PolicyInput>
  const { eye_break = true, ...time } = { windows: {}, ...p.quota }
  const domains = { limit_categories: [], ...p.domains }
  return { ...p, quota: time, eye_break, domains }
}

/** Plain-language sentence about an audit item, for the child. */
export function kidSentence(a: {
  action: string
  actor: string
  old: unknown
  new: unknown
}): string {
  const who = a.actor.startsWith("parent:")
    ? "Bố mẹ"
    : a.actor.startsWith("child:")
      ? "Em"
      : "Ứng dụng OGK"
  if (a.action === "policy.update") {
    const o = parts(a.old)
    const n = parts(a.new)
    const names: Record<string, string> = {
      quota: "thời gian dùng máy",
      eye_break: "lời nhắc nghỉ mắt",
      schedule: "giờ được dùng máy",
      apps: "luật về ứng dụng",
      domains: "các trang web bị chặn",
    }
    const changed = Object.keys(names).filter(
      (k) =>
        !SYSTEM_KEYS.includes(k) &&
        JSON.stringify(o[k]) !== JSON.stringify(n[k])
    )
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
    "task.create": "đã giao cho em nhiệm vụ",
    "task.done": "đã báo làm xong nhiệm vụ",
    "task.return": "đã nhờ em làm lại nhiệm vụ",
    "task.approve": "đã cho em thêm giờ vì làm xong nhiệm vụ",
    "task.delete": "đã xóa nhiệm vụ",
    "child.data_wipe": "đã xóa dữ liệu dùng máy của em",
  }
  const item = a.new ?? a.old
  const title = isObj(item) && item.title ? ` “${item.title}”` : "" // only tasks have one
  return m[a.action]
    ? `${who} ${m[a.action]}${title}`
    : `${who}: ${actionLabel(a.action).toLowerCase()}`
}
