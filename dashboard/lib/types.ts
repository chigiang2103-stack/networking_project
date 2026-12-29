export type Category =
  | "education"
  | "entertainment"
  | "social"
  | "game"
  | "inappropriate"
  | "uncategorized"
  | "vpn_proxy"
  | "doh"

export interface Child {
  id: number
  nickname: string
  birth_year: number
  consent_at: string | null
}

export interface Device {
  id: number
  name: string
  last_seen: string | null
  applied_version: number | null
  clock_skew_sec: number | null
  paused: boolean // OGK stopped itself there: its tray icon cannot be shown
  revoked: boolean
}

export interface AppRule {
  name: string
  sha256: string | null
}

/** Hours a group may be used: days = Mon..Sun as 7 chars of 0/1; "HH:MM", start < end. */
export interface GroupWindow {
  days: string
  start: string
  end: string
}

export interface PolicyInput {
  quota: {
    weekday_min: number
    weekend_min: number
    groups: Record<string, number | null>
    windows?: Record<string, GroupWindow>
    eye_break?: boolean // 20-20-20 eye rest; absent (saved before it existed) = on
  }
  schedule: string[]
  apps: { block: AppRule[]; allow: AppRule[]; group_of: Record<string, string> }
  domains: {
    block: string[]
    allow: string[]
    block_categories: Category[]
    limit_categories: Category[]
    safesearch: boolean
    block_doh: boolean
  }
}

export interface Policy {
  version: number
  body: PolicyInput & Record<string, unknown>
  signature: string
}

export interface Report {
  range: "day" | "week"
  days: { day: string; used_sec: number; groups?: Record<string, number> }[]
  top_apps: { subject: string; duration_sec: number }[]
  top_domains: { subject: string; count: number }[]
  blocked: { apps: number; domains: number }
  pending_requests: number
  limit_today_sec: number | null
  by_group: { group: string; sec: number; pct: number }[]
  groups_today: Record<string, number>
  use_by_slot: number[] // seconds used in each half hour of today
}

export interface KidRequest {
  id: number
  type: string
  subject: string
  minutes: number | null
  status: "pending" | "approved" | "denied" | string
  reply: string | null
  created_at: string
  resolved_at: string | null
}

/** Something the parent asks for, worth extra minutes: open → done (the child) → approved (the parent). */
export interface Task {
  id: number
  title: string
  kind: "chore" | "study" | "other"
  minutes: number
  status: "open" | "done" | "approved"
  created_at: string
  done_at: string | null
  resolved_at: string | null
}

export interface AuditItem {
  ts: string
  actor: string
  ip: string | null
  action: string
  target: string
  old: unknown
  new: unknown
}

export interface AuditPage {
  items: AuditItem[]
  page: number
  has_more: boolean
}

/** GET /api/kid/me: today as the server last heard it from the child's computer. */
export interface KidMe {
  id: number
  nickname: string
  quota_groups: Record<string, number | null>
  windows: Record<string, GroupWindow>
  groups_today: Record<string, number>
  use_by_slot: number[]
  consent_at: string | null
  used_sec: number
  limit_sec: number | null
  schedule_today: string
  has_device: boolean
}
