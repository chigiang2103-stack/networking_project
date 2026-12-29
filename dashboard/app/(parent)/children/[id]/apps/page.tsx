"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { BadgeCheck, Plus, X } from "lucide-react"
import { ConflictBanner } from "@/components/conflict-banner"
import { ScheduleGrid } from "@/components/schedule-grid"
import { ErrorBox, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { usePolicy } from "@/hooks/use-policy"
import { isSha256 } from "@/lib/domain"
import { GROUP_LABEL, windowText } from "@/lib/groups"
import { gridToStrings, stringsToGrid, type Grid } from "@/lib/schedule"
import type { GroupWindow, PolicyInput } from "@/lib/types"
import { cn } from "@/lib/utils"

const GROUPS = ["education", "entertainment", "social", "game"] as const
const DAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
const SELECT =
  "h-10 rounded-lg border border-input bg-card px-3 text-sm focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"

type Row = {
  name: string
  sha256: string | null
  group: string
  allowed: boolean
}
type GroupRule = { budget: string; window: GroupWindow | null }

/** Apps the parent named anywhere: in the block list or in a group (by exe name). */
function toRows(apps: PolicyInput["apps"]): Row[] {
  const rows = new Map<string, Row>()
  for (const a of apps.block)
    rows.set(a.name.toLowerCase(), {
      name: a.name.toLowerCase(),
      sha256: a.sha256,
      group: "",
      allowed: false,
    })
  for (const [k, g] of Object.entries(apps.group_of)) {
    if (/^[0-9a-f]{64}$/.test(k)) continue // grouped by hash only: kept as is, not listed
    rows.set(k, {
      ...(rows.get(k) ?? { name: k, sha256: null, allowed: true }),
      group: g,
    })
  }
  return [...rows.values()]
}

function Editor({
  body,
  saving,
  onSave,
}: {
  body: PolicyInput
  saving: boolean
  onSave: (e: (c: PolicyInput) => PolicyInput) => Promise<boolean>
}) {
  const [weekday, setWeekday] = useState(String(body.quota.weekday_min))
  const [weekend, setWeekend] = useState(String(body.quota.weekend_min))
  const [eyeBreak, setEyeBreak] = useState(body.quota.eye_break ?? true)
  const [rules, setRules] = useState<Record<string, GroupRule>>(() =>
    Object.fromEntries(
      GROUPS.map((g) => [
        g,
        {
          budget:
            body.quota.groups[g] == null ? "" : String(body.quota.groups[g]),
          window: body.quota.windows?.[g] ?? null,
        },
      ])
    )
  )
  const [rows, setRows] = useState<Row[]>(() => toRows(body.apps))
  const [grid, setGrid] = useState<Grid>(() => stringsToGrid(body.schedule))
  const [name, setName] = useState("")
  const [hash, setHash] = useState("")
  const [group, setGroup] = useState("")
  const [err, setErr] = useState<string | null>(null)

  const setRule = (g: string, r: Partial<GroupRule>) =>
    setRules({ ...rules, [g]: { ...rules[g], ...r } })
  const setRow = (i: number, r: Partial<Row>) =>
    setRows(rows.map((x, j) => (j === i ? { ...x, ...r } : x)))

  function add() {
    const n = name.trim().toLowerCase() // the computer matches exe names in lower case
    const h = hash.trim().toLowerCase()
    if (!n || n.length > 128)
      return setErr("Nhập tên tệp ứng dụng, ví dụ: game.exe")
    if (h && !isSha256(h)) return setErr("SHA-256 gồm đúng 64 ký tự 0-9, a-f")
    if (rows.some((r) => r.name === n))
      return setErr("Ứng dụng này đã có trong danh sách")
    setRows([...rows, { name: n, sha256: h || null, group, allowed: true }])
    setName("")
    setHash("")
    setErr(null)
  }

  function submit(e: React.FormEvent) {
    e.preventDefault()
    const nums = [
      weekday,
      weekend,
      ...GROUPS.map((g) => rules[g].budget).filter((v) => v !== ""),
    ].map(Number)
    if (nums.some((n) => !Number.isInteger(n) || n < 0 || n > 1440))
      return setErr("Số phút phải từ 0 đến 1440")
    const bad = GROUPS.find(
      (g) =>
        rules[g].window &&
        !(
          rules[g].window!.start < rules[g].window!.end &&
          rules[g].window!.days.includes("1")
        )
    )
    if (bad)
      return setErr(
        `Khung giờ của nhóm ${GROUP_LABEL[bad]}: chọn ít nhất một ngày và giờ bắt đầu trước giờ kết thúc`
      )
    setErr(null)
    void onSave((cur) => {
      const groups: Record<string, number | null> = { ...cur.quota.groups }
      const windows: Record<string, GroupWindow> = {}
      for (const g of GROUPS) {
        if (rules[g].budget === "") delete groups[g]
        else groups[g] = Number(rules[g].budget)
        if (rules[g].window) windows[g] = rules[g].window!
      }
      const byHash = Object.fromEntries(
        Object.entries(cur.apps.group_of).filter(([k]) =>
          /^[0-9a-f]{64}$/.test(k)
        )
      )
      return {
        ...cur,
        quota: {
          ...cur.quota,
          weekday_min: Number(weekday),
          weekend_min: Number(weekend),
          groups,
          windows,
          eye_break: eyeBreak,
        },
        schedule: gridToStrings(grid),
        apps: {
          ...cur.apps,
          block: rows
            .filter((r) => !r.allowed)
            .map((r) => ({ name: r.name, sha256: r.sha256 })),
          group_of: {
            ...byHash,
            ...Object.fromEntries(
              rows.filter((r) => r.group).map((r) => [r.name, r.group])
            ),
          },
        },
      }
    })
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>Hạn mức mỗi ngày</CardTitle>
          <CardDescription>
            Tổng số phút bé được dùng máy trong một ngày.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="wd">Ngày thường (phút)</Label>
            <Input
              id="wd"
              type="number"
              inputMode="numeric"
              min={0}
              max={1440}
              required
              value={weekday}
              onChange={(e) => setWeekday(e.target.value)}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="we">Cuối tuần (phút)</Label>
            <Input
              id="we"
              type="number"
              inputMode="numeric"
              min={0}
              max={1440}
              required
              value={weekend}
              onChange={(e) => setWeekend(e.target.value)}
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Nghỉ mắt</CardTitle>
          <CardDescription>
            Sau 20 phút bé dùng máy liên tục, góc màn hình nhắc bé nhìn ra xa
            khoảng 6 mét trong 20 giây; máy không bị khóa.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <label className="flex min-h-8 w-fit items-center gap-3 text-sm">
            <Switch checked={eyeBreak} onCheckedChange={setEyeBreak} />
            Nhắc bé nghỉ mắt (20-20-20)
          </label>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Nhóm và khung giờ</CardTitle>
          <CardDescription>
            Áp dụng cho ứng dụng trong nhóm, và cho trang web của nhóm đó khi
            đặt ở mức &quot;Hạn chế&quot;. Ngoài khung giờ hoặc hết phút, máy
            đóng ứng dụng và cho bé biết lý do.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col divide-y">
          {GROUPS.map((g) => {
            const r = rules[g]
            return (
              <fieldset
                key={g}
                className="flex flex-col gap-3 py-4 first:pt-0 last:pb-0"
              >
                <legend className="sr-only">{GROUP_LABEL[g]}</legend>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-sm font-semibold" aria-hidden>
                    {GROUP_LABEL[g]}
                  </p>
                  <div className="flex items-center gap-3">
                    <Label htmlFor={`b-${g}`} className="text-muted-foreground">
                      Tối đa (phút/ngày)
                    </Label>
                    <Input
                      id={`b-${g}`}
                      type="number"
                      inputMode="numeric"
                      min={0}
                      max={1440}
                      placeholder="Không giới hạn"
                      value={r.budget}
                      onChange={(e) => setRule(g, { budget: e.target.value })}
                      className="w-40"
                    />
                  </div>
                </div>
                <label className="flex min-h-8 items-center gap-3 self-start text-sm">
                  <Switch
                    checked={!!r.window}
                    onCheckedChange={(on) =>
                      setRule(g, {
                        window: on
                          ? { days: "1111111", start: "06:00", end: "21:00" }
                          : null,
                      })
                    }
                  />
                  Chỉ dùng trong khung giờ
                </label>
                {r.window && (
                  <div className="flex flex-wrap items-center gap-2">
                    <div
                      role="group"
                      aria-label={`Ngày của nhóm ${GROUP_LABEL[g]}`}
                      className="flex gap-1"
                    >
                      {DAYS.map((d, i) => {
                        const on = r.window!.days[i] === "1"
                        return (
                          <button
                            key={d}
                            type="button"
                            aria-pressed={on}
                            onClick={() =>
                              setRule(g, {
                                window: {
                                  ...r.window!,
                                  days:
                                    r.window!.days.slice(0, i) +
                                    (on ? "0" : "1") +
                                    r.window!.days.slice(i + 1),
                                },
                              })
                            }
                            className={cn(
                              "size-10 rounded-lg text-sm font-medium transition-colors duration-150 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                              on
                                ? "bg-primary text-primary-foreground"
                                : "bg-muted text-muted-foreground"
                            )}
                          >
                            {d}
                          </button>
                        )
                      })}
                    </div>
                    <Label htmlFor={`s-${g}`} className="sr-only">
                      Từ
                    </Label>
                    <Input
                      id={`s-${g}`}
                      type="time"
                      value={r.window.start}
                      onChange={(e) =>
                        setRule(g, {
                          window: { ...r.window!, start: e.target.value },
                        })
                      }
                      className="w-32"
                    />
                    <span aria-hidden>–</span>
                    <Label htmlFor={`e-${g}`} className="sr-only">
                      Đến
                    </Label>
                    <Input
                      id={`e-${g}`}
                      type="time"
                      value={r.window.end}
                      onChange={(e) =>
                        setRule(g, {
                          window: { ...r.window!, end: e.target.value },
                        })
                      }
                      className="w-32"
                    />
                  </div>
                )}
              </fieldset>
            )
          })}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Ứng dụng</CardTitle>
          <CardDescription>
            Máy nhận ra ứng dụng qua tên tệp. Thêm mã SHA-256 nếu lo bé đổi tên
            tệp. Tắt công tắc để chặn.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {rows.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Chưa có ứng dụng nào. Thêm ở dưới để xếp nhóm hoặc chặn.
            </p>
          ) : (
            <ul className="divide-y border-y">
              {rows.map((r, i) => {
                const rule = r.group
                  ? [
                      rules[r.group]?.window
                        ? windowText(rules[r.group].window!)
                        : null,
                      rules[r.group]?.budget
                        ? `tối đa ${rules[r.group].budget} phút/ngày`
                        : null,
                    ]
                      .filter(Boolean)
                      .join(", ")
                  : ""
                return (
                  <li
                    key={r.name}
                    className="flex flex-wrap items-center gap-3 py-3"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-center gap-2 text-sm font-medium break-all">
                        {r.name}
                        {r.sha256 && (
                          <span
                            title={r.sha256}
                            className="inline-flex items-center gap-1 rounded-sm bg-muted px-2 py-0.5 font-mono text-xs text-muted-foreground"
                          >
                            <BadgeCheck className="size-3.5" aria-hidden />{" "}
                            SHA-256
                          </span>
                        )}
                      </span>
                      <span className="block text-sm text-muted-foreground">
                        {!r.allowed
                          ? "Đang chặn"
                          : rule ||
                            (r.group
                              ? "Không giới hạn riêng"
                              : "Không thuộc nhóm nào")}
                      </span>
                    </span>
                    <label className="sr-only" htmlFor={`g-${i}`}>
                      Nhóm của {r.name}
                    </label>
                    <select
                      id={`g-${i}`}
                      value={r.group}
                      onChange={(e) => setRow(i, { group: e.target.value })}
                      className={SELECT}
                    >
                      <option value="">Không nhóm</option>
                      {GROUPS.map((g) => (
                        <option key={g} value={g}>
                          {GROUP_LABEL[g]}
                        </option>
                      ))}
                    </select>
                    <Switch
                      checked={r.allowed}
                      onCheckedChange={(on) => setRow(i, { allowed: on })}
                      aria-label={`${r.allowed ? "Đang cho phép" : "Đang chặn"} ${r.name}`}
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label={`Bỏ ${r.name} khỏi danh sách`}
                      onClick={() => setRows(rows.filter((_, j) => j !== i))}
                    >
                      <X aria-hidden />
                    </Button>
                  </li>
                )
              })}
            </ul>
          )}
          <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto_auto] sm:items-end">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="app-name">Tên tệp</Label>
              <Input
                id="app-name"
                value={name}
                placeholder="game.exe"
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="app-hash">SHA-256 (không bắt buộc)</Label>
              <Input
                id="app-hash"
                value={hash}
                onChange={(e) => setHash(e.target.value)}
                className="font-mono"
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="app-group">Nhóm</Label>
              <select
                id="app-group"
                value={group}
                onChange={(e) => setGroup(e.target.value)}
                className={SELECT}
              >
                <option value="">Không nhóm</option>
                {GROUPS.map((g) => (
                  <option key={g} value={g}>
                    {GROUP_LABEL[g]}
                  </option>
                ))}
              </select>
            </div>
            <Button type="button" variant="outline" onClick={add}>
              <Plus aria-hidden /> Thêm
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Giờ được dùng máy trong tuần</CardTitle>
          <CardDescription>
            Mỗi ô là 30 phút. Ô xanh là giờ bé được dùng máy, giống dải giờ ở
            trang Tổng quan.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ScheduleGrid grid={grid} onChange={setGrid} />
        </CardContent>
      </Card>

      {err && (
        <p role="alert" className="text-sm font-medium text-destructive">
          {err}
        </p>
      )}
      <div className="sticky bottom-0 z-10 -mx-4 border-t bg-background px-4 py-3 sm:-mx-6 sm:px-6">
        <Button type="submit" disabled={saving}>
          {saving ? "Đang lưu…" : "Lưu thay đổi"}
        </Button>
      </div>
    </form>
  )
}

export default function AppsPage() {
  const { id } = useParams<{ id: string }>()
  const p = usePolicy(id)
  return (
    <div className="flex flex-col gap-4">
      {p.conflict && <ConflictBanner onReload={p.reload} />}
      {p.error && p.data && <ErrorBox message={p.error} onRetry={p.reload} />}
      <Gate state={p}>
        {(pol) => (
          <Editor
            key={pol.version}
            body={pol.body}
            saving={p.saving}
            onSave={p.save}
          />
        )}
      </Gate>
    </div>
  )
}
