"use client"

import { useEffect, useState } from "react"
import { useParams } from "next/navigation"
import {
  Clock,
  Coffee,
  ExternalLink,
  Infinity as NoLimit,
  Lock,
  LockOpen,
  Plus,
  Unplug,
} from "lucide-react"
import { toast } from "sonner"
import { ConfirmDialog } from "@/components/confirm-dialog"
import { Empty, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useLoad } from "@/hooks/use-load"
import { api, errText, send } from "@/lib/api"
import { offlineNote } from "@/lib/commands"
import type { Device } from "@/lib/types"
import { formatVn } from "@/lib/time"
import { parseMinutes } from "@/lib/minutes"

type CmdType =
  "lock_now" | "unlock" | "add_minutes" | "take_break" | "lift_limit"

function Enroll({ childId }: { childId: string }) {
  const [ok, setOk] = useState(false)
  const [busy, setBusy] = useState(false)
  const [code, setCode] = useState<{ code: string; expires_at: string } | null>(
    null
  )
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
      setCode(
        await send(`/api/children/${childId}/enroll-codes`, "POST", {
          guardian_confirmed: true,
        })
      )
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
        <CardDescription>
          Tạo mã rồi nhập vào ứng dụng OGK trên máy của bé. Mã dùng một lần, có
          hiệu lực 10 phút.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="flex items-start gap-3">
          <Checkbox
            id="guardian"
            checked={ok}
            onCheckedChange={(v) => setOk(v === true)}
          />
          <Label htmlFor="guardian" className="min-h-6 leading-snug">
            Tôi là bố, mẹ hoặc người giám hộ hợp pháp của bé
          </Label>
        </div>
        <div>
          <Button onClick={make} disabled={!ok || busy}>
            <Plus aria-hidden /> Tạo mã ghép đôi
          </Button>
        </div>
        {code && (
          <div
            role="status"
            className="rounded-lg border bg-muted p-4 text-center"
          >
            <p className="font-mono text-4xl font-medium tracking-widest tabular-nums">
              {code.code}
            </p>
            <p className="mt-2 text-sm text-muted-foreground">
              {left > 0
                ? `Còn ${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`
                : "Mã đã hết hạn, hãy tạo mã mới"}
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
      const r = await send<{ id: number; delivered: boolean }>(
        `/api/devices/${d.id}/commands`,
        "POST",
        body
      )
      setSent(
        r.delivered ? "Đã gửi tới máy" : `Đã ghi nhận: ${offlineNote(type)}`
      )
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
    <li className="flex flex-col gap-4 rounded-xl border bg-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-base font-semibold">{d.name}</p>
        <Button
          variant="outline"
          onClick={() => setRevoke(true)}
          aria-label={`Gỡ thiết bị ${d.name}`}
        >
          <Unplug aria-hidden /> Gỡ
        </Button>
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-muted-foreground">Lần cuối có mạng</dt>
          <dd>{formatVn(d.last_seen)}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Phiên bản luật</dt>
          <dd>{d.applied_version ?? "chưa áp dụng"}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Độ lệch đồng hồ</dt>
          <dd>
            {d.clock_skew_sec == null ? "chưa rõ" : `${d.clock_skew_sec} giây`}
          </dd>
        </div>
      </dl>
      <div className="flex flex-wrap items-end gap-2">
        <Button onClick={() => cmd("lock_now")}>
          <Lock aria-hidden /> Khóa ngay
        </Button>
        <Button variant="outline" onClick={() => cmd("unlock")}>
          <LockOpen aria-hidden /> Mở khóa
        </Button>
        <Button
          variant="outline"
          onClick={() => cmd("take_break")}
          title="Khóa máy 15 phút rồi tự mở lại"
        >
          <Coffee aria-hidden /> Cho nghỉ 15 phút
        </Button>
        <Button
          variant="outline"
          onClick={() => cmd("lift_limit")}
          title="Không giới hạn số phút hôm nay; khung giờ vẫn giữ"
        >
          <NoLimit aria-hidden /> Bỏ giới hạn hôm nay
        </Button>
        <div className="flex items-end gap-2">
          <div className="flex flex-col gap-1">
            <Label htmlFor={`min-${d.id}`} className="text-xs">
              Số phút
            </Label>
            <Input
              id={`min-${d.id}`}
              type="number"
              min={1}
              max={240}
              value={minutes}
              onChange={(e) => setMinutes(e.target.value)}
              className="w-20"
            />
          </div>
          <Button variant="outline" onClick={() => cmd("add_minutes")}>
            <Clock aria-hidden /> +{minutes || "?"} phút
          </Button>
        </div>
      </div>
      <p className="text-xs text-muted-foreground">
        Bé thấy thông báo mỗi khi bạn gửi lệnh. Khi mất mạng, máy vẫn chạy theo
        luật đã lưu.
      </p>
      {sent && (
        <p role="status" className="text-sm font-medium">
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

export default function RemotePage() {
  const { id } = useParams<{ id: string }>()
  const devices = useLoad(
    () => api<Device[]>(`/api/children/${id}/devices`),
    [id]
  )

  async function openKid() {
    try {
      const r = await send<{ url: string }>(
        `/api/children/${id}/kid-link`,
        "POST"
      )
      if (!window.open(r.url, "_blank", "noopener"))
        window.location.assign(r.url)
    } catch (e) {
      toast.error(errText(e))
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <section aria-labelledby="dev-h" className="flex flex-col gap-3">
        <h2 id="dev-h" className="text-base font-semibold">
          Máy đã ghép đôi
        </h2>
        <Gate state={devices}>
          {(list) => {
            const active = list.filter((d) => !d.revoked)
            return active.length === 0 ? (
              <Empty
                title="Chưa có máy nào được ghép đôi"
                hint="Tạo mã ghép đôi bên dưới và nhập vào ứng dụng OGK trên máy của bé."
              />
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
          <CardTitle>Màn hình của bé</CardTitle>
          <CardDescription>
            Xem đúng những gì bé nhìn thấy trên máy: thời gian còn lại, quyền
            hôm nay, yêu cầu đã gửi.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="outline" onClick={openKid}>
            <ExternalLink aria-hidden /> Mở trong tab mới
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}
