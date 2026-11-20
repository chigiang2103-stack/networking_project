"use client"

import { useEffect, useState } from "react"
import Link from "next/link"
import { useParams } from "next/navigation"
import { Clock, Coffee, ExternalLink, Infinity as NoLimit, Lock, LockOpen, Plus, Trash2, Unplug } from "lucide-react"
import { toast } from "sonner"
import { useChild } from "@/components/child-context"
import { ConfirmDialog } from "@/components/confirm-dialog"
import { DayRibbon } from "@/components/day-ribbon"
import { Empty, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useLoad } from "@/hooks/use-load"
import { api, errText, send } from "@/lib/api"
import type { Device, Policy, Report } from "@/lib/types"
import { formatVn } from "@/lib/time"
import { parseMinutes } from "@/lib/minutes"

type CmdType = "lock_now" | "unlock" | "add_minutes" | "take_break" | "lift_limit"

function Enroll({ childId }: { childId: string }) {
  const [ok, setOk] = useState(false)
  const [busy, setBusy] = useState(false)
  const [code, setCode] = useState<{ code: string; expires_at: string } | null>(null)
  const [left, setLeft] = useState(0)

  useEffect(() => {
    if (!code) return
    const end = Date.now() + 10 * 60_000 // server TTL is 10 minutes; avoids clock-format ambiguity
    const t = setInterval(() => {
      const s = Math.max(0, Math.round((end - Date.now()) / 1000))
      setLeft(s)
      if (s === 0) clearInterval(t)
    }, 1000)
    return () => clearInterval(t)
  }, [code])

  async function make() {
    setBusy(true)
    try {
      setCode(await send(`/api/children/${childId}/enroll-codes`, "POST", { guardian_confirmed: true }))
      setLeft(600)
    } catch (e) {
      toast.error(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Ghép đôi máy mới</CardTitle>
        <CardDescription>Tạo mã rồi nhập vào ứng dụng OGK trên máy của con. Mã dùng một lần, có hiệu lực 10 phút.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="flex items-start gap-3">
          <Checkbox id="guardian" checked={ok} onCheckedChange={(v) => setOk(v === true)} />
          <Label htmlFor="guardian" className="min-h-6 leading-snug">
            Tôi là cha/mẹ hoặc người giám hộ hợp pháp của trẻ
          </Label>
        </div>
        <div>
          <Button onClick={make} disabled={!ok || busy} className="min-h-11">
            <Plus aria-hidden /> Tạo mã ghép đôi
          </Button>
        </div>
        {code && (
          <div role="status" className="rounded-lg border bg-muted p-4 text-center">
            <p className="font-mono text-4xl font-bold tracking-[0.3em]">{code.code}</p>
            <p className="mt-2 text-sm text-muted-foreground">
              {left > 0 ? `Còn ${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}` : "Mã đã hết hạn, hãy tạo mã mới"}
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function DeviceCard({ d, onChanged }: { d: Device; onChanged: () => void }) {
  const [minutes, setMinutes] = useState("15")
  const [sent, setSent] = useState<string | null>(null)
  const [revoke, setRevoke] = useState(false)
  const [busy, setBusy] = useState(false)

  async function cmd(type: CmdType) {
    try {
      let body: Record<string, unknown> = { type }
      if (type === "add_minutes") {
        const m = parseMinutes(minutes, 1, 240)
        if (!m.ok) return toast.error(m.error)
        body = { type, minutes: m.value }
      }
      if (type === "take_break") body = { type, minutes: 15 }
      const r = await send<{ id: number; delivered: boolean }>(`/api/devices/${d.id}/commands`, "POST", body)
      setSent(r.delivered ? "Đã gửi tới máy" : "Sẽ gửi khi máy online")
    } catch (e) {
      toast.error(errText(e))
    }
  }

  async function doRevoke() {
    setBusy(true)
    try {
      await send(`/api/devices/${d.id}`, "DELETE")
      toast.success("Đã gỡ thiết bị")
      setRevoke(false)
      onChanged()
    } catch (e) {
      toast.error(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className="flex flex-col gap-4 rounded-2xl border bg-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-lg font-medium">{d.name}</p>
        <Button variant="outline" onClick={() => setRevoke(true)} className="min-h-11" aria-label={`Gỡ thiết bị ${d.name}`}>
          <Unplug aria-hidden /> Gỡ
        </Button>
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-muted-foreground">Lần cuối online</dt>
          <dd>{formatVn(d.last_seen)}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Phiên bản chính sách</dt>
          <dd>{d.applied_version ?? "chưa áp dụng"}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Độ lệch đồng hồ</dt>
          <dd>{d.clock_skew_sec == null ? "—" : `${d.clock_skew_sec} giây`}</dd>
        </div>
      </dl>
      <div className="flex flex-wrap items-end gap-2">
        <Button onClick={() => cmd("lock_now")} className="min-h-11">
          <Lock aria-hidden /> Khóa ngay
        </Button>
        <Button variant="outline" onClick={() => cmd("unlock")} className="min-h-11">
          <LockOpen aria-hidden /> Mở khóa
        </Button>
        <Button variant="outline" onClick={() => cmd("take_break")} className="min-h-11" title="Khóa máy 15 phút rồi tự mở lại">
          <Coffee aria-hidden /> Cho nghỉ 15 phút
        </Button>
        <Button variant="outline" onClick={() => cmd("lift_limit")} className="min-h-11" title="Không giới hạn số phút hôm nay; khung giờ vẫn giữ">
          <NoLimit aria-hidden /> Bỏ giới hạn hôm nay
        </Button>
        <div className="flex items-end gap-2">
          <div className="flex flex-col gap-1">
            <Label htmlFor={`min-${d.id}`} className="text-xs">
              Số phút
            </Label>
            <Input id={`min-${d.id}`} type="number" min={1} max={240} value={minutes} onChange={(e) => setMinutes(e.target.value)} className="h-11 w-20" />
          </div>
          <Button variant="outline" onClick={() => cmd("add_minutes")} className="min-h-11">
            <Clock aria-hidden /> +{minutes || "?"} phút
          </Button>
        </div>
      </div>
      <p className="text-xs text-muted-foreground">Mọi lệnh đều hiện thông báo trên máy của con. Mất mạng thì máy vẫn áp đúng luật đã lưu.</p>
      {sent && (
        <p role="status" className="text-sm font-medium text-brand">
          {sent}
        </p>
      )}
      <ConfirmDialog
        open={revoke}
        onOpenChange={setRevoke}
        title={`Gỡ ${d.name}?`}
        description="Máy này sẽ ngừng nhận luật từ OGK. Muốn dùng lại phải ghép đôi lại."
        confirmLabel="Gỡ thiết bị"
        destructive
        busy={busy}
        onConfirm={doRevoke}
      />
    </li>
  )
}

function Danger({ childId, onWiped }: { childId: string; onWiped: () => void }) {
  const child = useChild()
  const [open, setOpen] = useState(false)
  const [typed, setTyped] = useState("")
  const [busy, setBusy] = useState(false)

  async function wipe() {
    setBusy(true)
    try {
      await send(`/api/children/${childId}/data`, "DELETE")
      toast.success("Đã xóa toàn bộ dữ liệu của con")
      setOpen(false)
      setTyped("")
      onWiped()
    } catch (e) {
      toast.error(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Dữ liệu của con</CardTitle>
        <CardDescription>Dữ liệu tự xóa sau 90 ngày. Bạn cũng có thể xóa ngay, kể cả dữ liệu lưu trên máy của con.</CardDescription>
      </CardHeader>
      <CardContent>
        <Button variant="destructive" onClick={() => setOpen(true)} className="min-h-11">
          <Trash2 aria-hidden /> Xóa toàn bộ dữ liệu của con tôi
        </Button>
        <ConfirmDialog
          open={open}
          onOpenChange={setOpen}
          title="Xóa toàn bộ dữ liệu?"
          description={`Việc này không thể hoàn tác. Gõ lại biệt danh "${child.nickname}" để xác nhận.`}
          confirmLabel="Xóa vĩnh viễn"
          destructive
          disabled={typed.trim() !== child.nickname}
          busy={busy}
          onConfirm={wipe}
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="wipe-confirm">Biệt danh</Label>
            <Input id="wipe-confirm" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" className="h-11" />
          </div>
        </ConfirmDialog>
      </CardContent>
    </Card>
  )
}

export default function OverviewPage() {
  const { id } = useParams<{ id: string }>()
  const today = useLoad(() => api<Report>(`/api/children/${id}/reports?range=day`), [id])
  const devices = useLoad(() => api<Device[]>(`/api/children/${id}/devices`), [id])
  const policy = useLoad(() => api<Policy>(`/api/children/${id}/policy`), [id])

  async function openKid() {
    try {
      const r = await send<{ url: string }>(`/api/children/${id}/kid-link`, "POST")
      if (!window.open(r.url, "_blank", "noopener")) window.location.assign(r.url)
    } catch (e) {
      toast.error(errText(e))
    }
  }

  return (
    <div className="flex flex-col gap-8">
      <Gate state={today}>
        {(r) => (
          <Gate state={policy}>
            {(p) => (
              <DayRibbon
                usedSec={r.days[0]?.used_sec ?? 0}
                limitSec={r.limit_today_sec}
                policy={p.body}
                aside={
                  r.pending_requests > 0 && (
                    <Link href={`/children/${id}/requests`} className="inline-flex min-h-9 items-center rounded-full bg-sun-soft px-3.5 text-sm font-semibold hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
                      {r.pending_requests} yêu cầu đang chờ
                    </Link>
                  )
                }
              />
            )}
          </Gate>
        )}
      </Gate>

      <section aria-labelledby="dev-h" className="flex flex-col gap-3">
        <h2 id="dev-h" className="text-xl font-bold">
          Thiết bị
        </h2>
        <Gate state={devices}>
          {(list) => {
            const active = list.filter((d) => !d.revoked)
            return active.length === 0 ? (
              <Empty title="Chưa có máy nào được ghép đôi" hint="Tạo mã ghép đôi bên dưới và nhập vào ứng dụng OGK trên máy của con." />
            ) : (
              <ul className="flex flex-col gap-3">
                {active.map((d) => (
                  <DeviceCard key={d.id} d={d} onChanged={devices.reload} />
                ))}
              </ul>
            )
          }}
        </Gate>
      </section>

      <Enroll childId={id} />

      <Card>
        <CardHeader>
          <CardTitle>Màn hình của con</CardTitle>
          <CardDescription>Xem đúng những gì con nhìn thấy: báo cáo dùng máy, luật đã đổi, và ứng dụng ghi nhận gì.</CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="outline" onClick={openKid} className="min-h-11">
            <ExternalLink aria-hidden /> Mở màn hình của con
          </Button>
        </CardContent>
      </Card>

      <Danger childId={id} onWiped={() => { today.reload(); devices.reload() }} />
    </div>
  )
}
