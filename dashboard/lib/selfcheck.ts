import assert from "node:assert/strict"
import { gridToStrings, stringsToGrid } from "./schedule"
import { normalizeDomain } from "./domain"
import { formatMinutes, formatVn } from "./time"

const rows = Array.from({ length: 7 }, () => "000000000000111111111111111111111111111111000000")
assert.deepEqual(gridToStrings(stringsToGrid(rows)), rows)
assert.ok(gridToStrings(stringsToGrid(rows)).every((r) => /^[01]{48}$/.test(r)))

assert.deepEqual(normalizeDomain("  Example.TEST "), { ok: true, value: "example.test" })
for (const bad of ["https://a.vn", "a.vn/x", "a", "a.vn:80", "", "-.vn.1"]) assert.equal(normalizeDomain(bad).ok, false, bad)

assert.equal(formatMinutes(45), "45 phút")
assert.equal(formatMinutes(80), "1 giờ 20 phút")
assert.equal(formatMinutes(120), "2 giờ")
assert.equal(formatVn("2026-11-10T16:30:00"), "10/11/2026 23:30")
assert.equal(formatVn("2026-11-10T17:30:00Z"), "11/11/2026 00:30")
import { parseMinutes } from "./minutes"
assert.deepEqual(parseMinutes("15", 1, 240), { ok: true, value: 15 })
for (const bad of ["", " ", "0", "241", "1.5", "abc"]) assert.equal(parseMinutes(bad, 1, 240).ok, false, bad)
assert.equal(parseMinutes("4", 5, 120).ok, false)
assert.equal(parseMinutes("120", 5, 120).ok, true)
import { vnSlot } from "./schedule"
assert.deepEqual(vnSlot(new Date("2026-11-13T17:40:00Z")), { day: 5, slot: 1, weekend: true }) // Sat 00:40 in Vietnam
assert.deepEqual(vnSlot(new Date("2026-11-11T03:00:00Z")), { day: 2, slot: 20, weekend: false }) // Wed 10:00
import { daysText, groupStates, inWindow } from "./groups"
assert.equal(daysText("0000011"), "T7–CN")
assert.equal(daysText("1111100"), "T2–T6")
assert.equal(daysText("1010000"), "T2, T4")
const sat1930 = new Date("2026-11-14T12:30:00Z") // Saturday 19:30 in Vietnam
assert.equal(inWindow({ days: "0000011", start: "19:00", end: "20:00" }, sat1930), true)
assert.equal(inWindow({ days: "0000011", start: "19:00", end: "20:00" }, new Date("2026-11-14T13:00:00Z")), false) // 20:00 excluded
const gs = groupStates({ entertainment: 60, game: 60 }, { game: { days: "0000011", start: "19:00", end: "20:00" } }, { entertainment: 2700 }, new Date("2026-11-11T03:00:00Z"))
assert.deepEqual(gs.map((g) => [g.group, g.text]), [["entertainment", "Còn 15p"], ["game", "Ngoài giờ"]])
import { applyPreset, matchPreset, recommended } from "./presets"
assert.equal(recommended(2017, new Date("2026-06-01")), "9-11")
const base = { quota: { weekday_min: 90, weekend_min: 120, groups: {} }, schedule: ["1".repeat(48)], apps: { block: [], allow: [], group_of: {} }, domains: { block: ["x.example"], allow: [], block_categories: [], limit_categories: [], safesearch: false, block_doh: false } }
const p911 = applyPreset(base as never, "9-11")
assert.equal(matchPreset(p911), "9-11")
assert.deepEqual(p911.domains.block, ["x.example"]) // keeps the parent's own lists
assert.equal(matchPreset({ ...p911, quota: { ...p911.quota, weekday_min: 100 } }), null)
import { shortDuration } from "./time"
assert.equal(shortDuration(45 * 60), "45p")
assert.equal(shortDuration(105 * 60), "1g 45p")
assert.equal(shortDuration(0), "0p")
assert.equal(shortDuration(30), "<1p")
assert.equal(shortDuration(120 * 60), "2g")
console.log("selfcheck ok")
