import assert from "node:assert/strict"
import { gridToStrings, stringsToGrid } from "./schedule"
import { normalizeDomain } from "./domain"
import { formatMinutes, formatVn } from "./time"

const rows = Array.from(
  { length: 7 },
  () => "000000000000111111111111111111111111111111000000"
)
assert.deepEqual(gridToStrings(stringsToGrid(rows)), rows)
assert.ok(gridToStrings(stringsToGrid(rows)).every((r) => /^[01]{48}$/.test(r)))

assert.deepEqual(normalizeDomain("  Example.TEST "), {
  ok: true,
  value: "example.test",
})
for (const bad of ["https://a.vn", "a.vn/x", "a", "a.vn:80", "", "-.vn.1"])
  assert.equal(normalizeDomain(bad).ok, false, bad)

assert.equal(formatMinutes(45), "45 phút")
assert.equal(formatMinutes(80), "1 giờ 20 phút")
assert.equal(formatMinutes(120), "2 giờ")
assert.equal(formatVn("2026-11-10T16:30:00"), "10/11/2026 23:30")
assert.equal(formatVn("2026-11-10T17:30:00Z"), "11/11/2026 00:30")
import { parseMinutes } from "./minutes"
assert.deepEqual(parseMinutes("15", 1, 240), { ok: true, value: 15 })
for (const bad of ["", " ", "0", "241", "1.5", "abc"])
  assert.equal(parseMinutes(bad, 1, 240).ok, false, bad)
assert.equal(parseMinutes("4", 5, 120).ok, false)
assert.equal(parseMinutes("120", 5, 120).ok, true)
import { vnSlot } from "./schedule"
assert.deepEqual(vnSlot(new Date("2026-11-13T17:40:00Z")), {
  day: 5,
  slot: 1,
  weekend: true,
}) // Sat 00:40 in Vietnam
assert.deepEqual(vnSlot(new Date("2026-11-11T03:00:00Z")), {
  day: 2,
  slot: 20,
  weekend: false,
}) // Wed 10:00
import { daysText, groupStates, inWindow } from "./groups"
assert.equal(daysText("0000011"), "T7–CN")
assert.equal(daysText("1111100"), "T2–T6")
assert.equal(daysText("1010000"), "T2, T4")
const sat1930 = new Date("2026-11-14T12:30:00Z") // Saturday 19:30 in Vietnam
assert.equal(
  inWindow({ days: "0000011", start: "19:00", end: "20:00" }, sat1930),
  true
)
assert.equal(
  inWindow(
    { days: "0000011", start: "19:00", end: "20:00" },
    new Date("2026-11-14T13:00:00Z")
  ),
  false
) // 20:00 excluded
const gs = groupStates(
  { entertainment: 60, game: 60 },
  { game: { days: "0000011", start: "19:00", end: "20:00" } },
  { entertainment: 2700 },
  new Date("2026-11-11T03:00:00Z")
)
assert.deepEqual(
  gs.map((g) => [g.group, g.text]),
  [
    ["entertainment", "Còn 15p"],
    ["game", "Ngoài giờ"],
  ]
)
import { applyPreset, matchPreset, PRESETS, recommended } from "./presets"
assert.equal(recommended(2017, new Date("2026-06-01")), "9-11")
const base = {
  quota: { weekday_min: 90, weekend_min: 120, groups: {} },
  schedule: ["1".repeat(48)],
  apps: { block: [], allow: [], group_of: {} },
  domains: {
    block: ["x.example"],
    allow: [],
    block_categories: [],
    limit_categories: [],
    safesearch: false,
    block_doh: false,
  },
}
const p911 = applyPreset(base as never, "9-11")
assert.equal(matchPreset(p911), "9-11")
assert.deepEqual(p911.domains.block, ["x.example"]) // keeps the parent's own lists
assert.equal(
  matchPreset({ ...p911, quota: { ...p911.quota, weekday_min: 100 } }),
  null
)
import { shortDuration } from "./time"
assert.equal(shortDuration(45 * 60), "45p")
assert.equal(shortDuration(105 * 60), "1g 45p")
assert.equal(shortDuration(0), "0p")
assert.equal(shortDuration(30), "<1p")
assert.equal(shortDuration(120 * 60), "2g")
import { dayState, vnMinute } from "./schedule"
const school = "0".repeat(12) + "1".repeat(30) + "0".repeat(6) // 06:00–21:00
assert.equal(vnMinute(new Date("2026-11-11T15:56:00Z")), 22 * 60 + 56) // the real clock, not the half hour
assert.deepEqual(dayState(school, 14 * 60, 42 * 60), {
  kind: "open",
  minutes: 42,
  until: "21:00",
})
assert.deepEqual(dayState(school, 20 * 60 + 45, 42 * 60), {
  kind: "open",
  minutes: 15,
  until: "21:00",
}) // the schedule ends first
assert.deepEqual(dayState(school, 20 * 60 + 45, null), {
  kind: "open",
  minutes: 15,
  until: "21:00",
}) // no quota today
assert.deepEqual(dayState(school, 5 * 60, 90 * 60), {
  kind: "wait",
  minutes: 90,
  opens: "06:00",
})
assert.deepEqual(dayState(school, 22 * 60 + 56, 42 * 60), { kind: "over" }) // was "Còn 42 phút dùng máy"
assert.deepEqual(dayState(school, 14 * 60, 0), { kind: "spent" })
assert.deepEqual(dayState(school, 22 * 60, 0), { kind: "over" })
assert.deepEqual(dayState("1".repeat(48), 23 * 60, 90 * 60), {
  kind: "open",
  minutes: 60,
  until: "24:00",
})
const split =
  "0".repeat(12) +
  "1".repeat(8) +
  "0".repeat(16) +
  "1".repeat(6) +
  "0".repeat(6) // 06–10, 18–21
assert.deepEqual(dayState(split, 12 * 60, 300 * 60), {
  kind: "wait",
  minutes: 180,
  opens: "18:00",
})
assert.deepEqual(dayState(split, 9 * 60, 300 * 60), {
  kind: "open",
  minutes: 240,
  until: "10:00",
}) // 1 h now + 3 h tonight
assert.deepEqual(dayState(school, 14 * 60, 30), {
  kind: "open",
  minutes: 1,
  until: "21:00",
}) // never "0 phút" while it still runs
import { appName } from "./app-names"
assert.equal(appName("mspaint.exe"), "Vẽ (Paint)")
assert.equal(appName("MSPaint.EXE"), "Vẽ (Paint)")
assert.equal(appName("truyen-tranh.exe"), "truyen-tranh")
import { actionLabel, diffLines, kidSentence, targetLabel } from "./audit"
const law = {
  version: 1,
  quota: { weekday_min: 90, weekend_min: 120, groups: {} },
  schedule: rows,
  apps: { block: [], allow: [], group_of: {} },
  domains: {
    block: ["a.vn"],
    allow: [],
    block_categories: ["game"],
    safesearch: true,
    block_doh: true,
  },
}
assert.deepEqual(diffLines(law, { ...law, version: 2 }), [])
assert.deepEqual(
  diffLines(law, {
    ...law,
    version: 2,
    quota: {
      weekday_min: 60,
      weekend_min: 120,
      groups: { game: 30 },
      windows: { game: { days: "0000011", start: "19:00", end: "20:00" } },
    },
    schedule: ["0".repeat(48), ...rows.slice(1)],
    apps: {
      block: [{ name: "x.exe", sha256: null }],
      allow: [],
      group_of: { "y.exe": "game" },
    },
    domains: {
      block: ["b.vn"],
      allow: [],
      block_categories: ["social"],
      limit_categories: ["game"],
      safesearch: false,
      block_doh: true,
    },
  }),
  [
    "Hạn mức ngày thường: 90 phút → 60 phút",
    "Tối đa mỗi ngày, Trò chơi: không giới hạn → 30 phút",
    "Khung giờ, Trò chơi: cả ngày → T7–CN, 19:00–20:00",
    "Giờ dùng máy, Thứ 2: 06:00–21:00 → không giờ nào",
    "Ứng dụng bị chặn: thêm x.exe",
    "Nhóm của y.exe: không nhóm → Trò chơi",
    "Tên miền bị chặn: thêm b.vn",
    "Tên miền bị chặn: bỏ a.vn",
    "Trang web, Mạng xã hội: cho phép → chặn",
    "Trang web, Trò chơi: chặn → hạn chế",
    "SafeSearch: bật → tắt",
  ]
)
assert.deepEqual(
  diffLines(null, { status: "approved", type: "more_time", x: 1 }),
  ["Trả lời: đồng ý", "Loại: xin thêm giờ", "x: 1"] // unknown fields stay visible, a log hides nothing
)
import { isOnline, pausedDevices } from "./devices"
const at = Date.parse("2026-12-24T12:00:00Z")
const pc = {
  id: 1,
  name: "PC",
  last_seen: "2026-12-24T11:58:00Z",
  applied_version: 1,
  clock_skew_sec: 0,
  paused: true,
  revoked: false,
}
assert.equal(isOnline(pc, at), true)
assert.equal(isOnline({ ...pc, last_seen: null }, at), false)
assert.deepEqual(
  pausedDevices(
    [
      pc,
      { ...pc, paused: false },
      { ...pc, revoked: true },
      { ...pc, last_seen: "2026-12-24T11:00:00Z" }, // off: what it last said no longer matters
    ],
    at
  ),
  [pc]
)
const eye = (eye_break: boolean) => ({
  ...law,
  quota: { ...law.quota, eye_break },
})
assert.equal(applyPreset(eye(false) as never, "9-11").quota.eye_break, false) // the parent's choice survives a preset
assert.deepEqual(diffLines(law, eye(true)), []) // saved before the eye reminder existed: absent means on
assert.deepEqual(diffLines(law, eye(false)), ["Nhắc nghỉ mắt: bật → tắt"])
assert.deepEqual(diffLines(eye(false), eye(true)), ["Nhắc nghỉ mắt: tắt → bật"])
const said = (action: string, o: unknown, n: unknown, actor = "parent:1") =>
  kidSentence({ action, actor, old: o, new: n })
const update = "policy.update"
assert.equal(said(update, law, eye(true)), "Bố mẹ đã đổi luật dùng máy")
assert.equal(said(update, law, eye(false)), "Bố mẹ đã đổi lời nhắc nghỉ mắt")
assert.equal(
  said(update, law, {
    ...law,
    quota: { ...law.quota, eye_break: true, windows: {} },
    domains: { ...law.domains, block: [], limit_categories: [] },
  }),
  "Bố mẹ đã đổi các trang web bị chặn"
) // the first save fills in every field the default policy lacks
assert.equal(
  said(update, law, { ...law, quota: { ...law.quota, weekday_min: 60 } }),
  "Bố mẹ đã đổi thời gian dùng máy"
)
assert.equal(said(update, null, null), "Bố mẹ đã đổi luật dùng máy")
const chore = { kind: "chore", minutes: 15, title: "Tưới cây" }
const choreLines = ["Loại: việc nhà", "Số phút: 15", "Việc cần làm: Tưới cây"]
assert.deepEqual(diffLines(null, chore), choreLines)
assert.deepEqual(diffLines(chore, null), choreLines) // deleted: the old value is all that tells what it was
assert.equal(targetLabel("task:3"), "nhiệm vụ số 3")
for (const [action, o, n, actor, sentence] of [
  ["task.create", null, chore, "parent:1", "Bố mẹ đã giao cho em nhiệm vụ"],
  ["task.done", null, chore, "child:1", "Em đã báo làm xong nhiệm vụ"],
  ["task.return", null, chore, "parent:1", "Bố mẹ đã nhờ em làm lại nhiệm vụ"],
  [
    "task.approve",
    null,
    chore,
    "parent:1",
    "Bố mẹ đã cho em thêm giờ vì làm xong nhiệm vụ",
  ],
  ["task.delete", chore, null, "parent:1", "Bố mẹ đã xóa nhiệm vụ"],
] as const) {
  assert.notEqual(actionLabel(action), action)
  assert.equal(said(action, o, n, actor), `${sentence} “Tưới cây”`)
}
import { KIND, kidTasks, SUGGESTIONS } from "./tasks"
import type { Task } from "./types"
for (const { key } of PRESETS) {
  assert.ok(SUGGESTIONS[key].length >= 5, key)
  for (const [title, minutes, kind] of SUGGESTIONS[key]) {
    assert.ok(title && title.length <= 120, title) // what the server accepts
    assert.ok(parseMinutes(String(minutes), 5, 60).ok, title)
    assert.ok(KIND[kind], title)
  }
}
const open: Task = {
  id: 1,
  title: "Tưới cây",
  kind: "chore",
  minutes: 15,
  status: "open",
  created_at: "2026-12-20T03:00:00Z",
  done_at: null,
  resolved_at: null,
}
const rewarded = (id: number, resolved_at: string): Task => ({
  ...open,
  id,
  status: "approved",
  resolved_at,
})
assert.deepEqual(
  kidTasks(
    [
      open,
      { ...open, id: 2, status: "done", done_at: "2026-12-20T04:00:00Z" },
      rewarded(3, "2026-12-28T17:05:00Z"), // 00:05 on 29/12 in Vietnam
      rewarded(4, "2026-12-28T16:55:00Z"), // 23:55 on 28/12
    ],
    new Date("2026-12-28T17:30:00Z") // 00:30 on 29/12
  ).map((t) => t.id),
  [1, 2, 3]
) // unfinished ones however old, rewarded ones only on the day itself
console.log("selfcheck ok")
