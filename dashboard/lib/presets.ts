import type { Category, PolicyInput } from "./types"

export type PresetKey = "6-8" | "9-11" | "12-14"

type Preset = {
  key: PresetKey
  ages: [number, number]
  label: string
  tone: string
  points: string[]
  weekday: number
  weekend: number
  groups: Record<string, number>
  windows: NonNullable<PolicyInput["quota"]["windows"]>
  block: Category[]
  limit: Category[]
}

/** Starting points by age: the software is temporary scaffolding, loosened as the child grows. */
export const PRESETS: Preset[] = [
  {
    key: "6-8",
    ages: [6, 8],
    label: "6–8 tuổi",
    tone: "Chặt chẽ",
    points: [
      "Chủ yếu ứng dụng học tập",
      "Không trò chơi, không mạng xã hội",
      "Giải trí tối đa 30 phút",
      "60–90 phút mỗi ngày",
    ],
    weekday: 60,
    weekend: 90,
    groups: { entertainment: 30, game: 0 },
    windows: {},
    block: ["inappropriate", "vpn_proxy", "social", "game", "uncategorized"],
    limit: ["entertainment"],
  },
  {
    key: "9-11",
    ages: [9, 11],
    label: "9–11 tuổi",
    tone: "Cân bằng",
    points: [
      "Học tập + giải trí có hạn (60 phút)",
      "Trò chơi tối T7–CN, 19:00–20:00",
      "Lọc web theo danh mục",
      "2 giờ mỗi ngày",
    ],
    weekday: 120,
    weekend: 120,
    groups: { entertainment: 60, game: 60 },
    windows: { game: { days: "0000011", start: "19:00", end: "20:00" } },
    block: ["inappropriate", "vpn_proxy", "social"],
    limit: ["entertainment", "game"],
  },
  {
    key: "12-14",
    ages: [12, 14],
    label: "12–14 tuổi",
    tone: "Nới dần",
    points: [
      "Con tự quản phần lớn",
      "Chỉ chặn nội dung độc hại",
      "Mạng xã hội tối đa 90 phút",
      "Báo cáo cùng xem, thỏa thuận thời gian",
    ],
    weekday: 150,
    weekend: 180,
    groups: { social: 90 },
    windows: {},
    block: ["inappropriate", "vpn_proxy"],
    limit: ["social"],
  },
]

export function recommended(birthYear: number, now = new Date()): PresetKey {
  const age = now.getFullYear() - birthYear
  return age <= 8 ? "6-8" : age <= 11 ? "9-11" : "12-14"
}

/** Replace time limits and category levels; keep the weekly schedule, apps, domain lists and the eye reminder. */
export function applyPreset(cur: PolicyInput, key: PresetKey): PolicyInput {
  const p = PRESETS.find((x) => x.key === key)!
  return {
    ...cur,
    quota: {
      ...cur.quota,
      weekday_min: p.weekday,
      weekend_min: p.weekend,
      groups: { ...p.groups },
      windows: structuredClone(p.windows),
    },
    domains: {
      ...cur.domains,
      block_categories: [...p.block],
      limit_categories: [...p.limit],
      safesearch: true,
      block_doh: true,
    },
  }
}

const same = (a: string[], b: string[]) =>
  a.length === b.length && [...a].sort().join() === [...b].sort().join()

/** Which preset the policy still matches, or null once the parent customised it. */
export function matchPreset(cur: PolicyInput): PresetKey | null {
  const p = PRESETS.find(
    (x) =>
      x.weekday === cur.quota.weekday_min &&
      x.weekend === cur.quota.weekend_min &&
      JSON.stringify(x.groups) ===
        JSON.stringify(
          Object.fromEntries(
            Object.entries(cur.quota.groups)
              .filter(([, v]) => v != null)
              .sort()
          )
        ) &&
      same(x.block, cur.domains.block_categories) &&
      same(x.limit, cur.domains.limit_categories ?? [])
  )
  return p?.key ?? null
}
