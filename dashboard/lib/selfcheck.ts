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
console.log("selfcheck ok")
