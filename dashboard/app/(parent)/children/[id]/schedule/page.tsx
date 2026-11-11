"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { ConflictBanner } from "@/components/conflict-banner"
import { ScheduleGrid } from "@/components/schedule-grid"
import { ErrorBox, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { usePolicy } from "@/hooks/use-policy"
import { gridToStrings, stringsToGrid, type Grid } from "@/lib/schedule"
import type { PolicyInput } from "@/lib/types"

const GROUPS: [string, string][] = [
  ["education", "Học tập"],
  ["entertainment", "Giải trí"],
  ["social", "Mạng xã hội"],
  ["game", "Trò chơi"],
]

function Editor({ body, saving, onSave }: { body: PolicyInput; saving: boolean; onSave: (e: (c: PolicyInput) => PolicyInput) => Promise<boolean> }) {
  const [weekday, setWeekday] = useState(String(body.quota.weekday_min))
  const [weekend, setWeekend] = useState(String(body.quota.weekend_min))
  const [groups, setGroups] = useState<Record<string, string>>(() =>
    Object.fromEntries(GROUPS.map(([k]) => [k, body.quota.groups[k] == null ? "" : String(body.quota.groups[k])])),
  )
  const [grid, setGrid] = useState<Grid>(() => stringsToGrid(body.schedule))
  const [err, setErr] = useState<string | null>(null)

  function submit(e: React.FormEvent) {
    e.preventDefault()
    const nums = [weekday, weekend, ...Object.values(groups).filter((v) => v !== "")].map(Number)
    if (nums.some((n) => !Number.isInteger(n) || n < 0 || n > 1440)) {
      setErr("Số phút phải từ 0 đến 1440")
      return
    }
    setErr(null)
    void onSave((cur) => {
      const g: Record<string, number | null> = { ...cur.quota.groups }
      for (const [k] of GROUPS) {
        if (groups[k] === "") delete g[k]
        else g[k] = Number(groups[k])
      }
      return { ...cur, quota: { weekday_min: Number(weekday), weekend_min: Number(weekend), groups: g }, schedule: gridToStrings(grid) }
    })
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>Hạn mức mỗi ngày</CardTitle>
          <CardDescription>Số phút tối đa con được dùng máy trong một ngày.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="wd">Ngày thường (phút)</Label>
            <Input id="wd" type="number" inputMode="numeric" min={0} max={1440} required value={weekday} onChange={(e) => setWeekday(e.target.value)} className="h-11" />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="we">Cuối tuần (phút)</Label>
            <Input id="we" type="number" inputMode="numeric" min={0} max={1440} required value={weekend} onChange={(e) => setWeekend(e.target.value)} className="h-11" />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Ngân sách theo nhóm ứng dụng</CardTitle>
          <CardDescription>Để trống nếu không giới hạn riêng cho nhóm đó.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          {GROUPS.map(([k, label]) => (
            <div key={k} className="flex flex-col gap-1.5">
              <Label htmlFor={`g-${k}`}>{label} (phút/ngày)</Label>
              <Input id={`g-${k}`} type="number" inputMode="numeric" min={0} max={1440} value={groups[k]} onChange={(e) => setGroups({ ...groups, [k]: e.target.value })} className="h-11" />
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Giờ được dùng máy</CardTitle>
          <CardDescription>Giờ Việt Nam. Ô xanh là khung giờ con được phép dùng máy.</CardDescription>
        </CardHeader>
        <CardContent>
          <ScheduleGrid grid={grid} onChange={setGrid} />
        </CardContent>
      </Card>

      {err && (
        <p role="alert" className="font-medium text-destructive">
          {err}
        </p>
      )}
      <div>
        <Button type="submit" disabled={saving} className="min-h-11">
          {saving ? "Đang lưu…" : "Lưu thay đổi"}
        </Button>
      </div>
    </form>
  )
}

export default function SchedulePage() {
  const { id } = useParams<{ id: string }>()
  const p = usePolicy(id)
  return (
    <div className="flex flex-col gap-4">
      {p.conflict && <ConflictBanner onReload={p.reload} />}
      {p.error && p.data && <ErrorBox message={p.error} onRetry={p.reload} />}
      <Gate state={p}>{(pol) => <Editor key={pol.version} body={pol.body} saving={p.saving} onSave={p.save} />}</Gate>
    </div>
  )
}
