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
console.log("selfcheck ok")
