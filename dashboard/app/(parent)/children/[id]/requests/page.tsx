"use client"

import { useState } from "react"
import { useParams } from "next/navigation"
import { Check, X } from "lucide-react"
import { toast } from "sonner"
import { Empty, Gate } from "@/components/states"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useLoad } from "@/hooks/use-load"
import { api, ApiError, errText, send } from "@/lib/api"
import { formatVn } from "@/lib/time"
import { parseMinutes } from "@/lib/minutes"
import type { KidRequest } from "@/lib/types"

const STATUS: Record<string, string> = {
  pending: "Đang chờ",
  approved: "Đã đồng ý",
  denied: "Đã từ chối",
}

function Item({ r, onDone }: { r: KidRequest; onDone: () => void }) {
  const [reply, setReply] = useState("")
  const [minutes, setMinutes] = useState(String(r.minutes ?? 15))
  const [busy, setBusy] = useState(false)
  const moreTime = r.type === "more_time"

  async function resolve(status: "approved" | "denied") {
    let mins: number | null = null
    if (moreTime && status === "approved") {
      const m = parseMinutes(minutes, 5, 120)
      if (!m.ok) return void toast.error(m.error)
      mins = m.value
    }
    setBusy(true)
    try {
      const body: Record<string, unknown> = { status }
      if (reply.trim()) body.reply = reply.trim()
      if (mins !== null) body.minutes = mins
      await send(`/api/requests/${r.id}`, "PATCH", body)
      toast.success(
        status === "approved" ? "Đã đồng ý yêu cầu" : "Đã từ chối yêu cầu"
      )
      onDone()
    } catch (e) {
      toast.error(errText(e))
      if (e instanceof ApiError && e.status === 409) onDone()
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className="flex flex-col gap-4 rounded-xl border bg-card p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="font-medium">
            {moreTime
              ? `Xin thêm ${r.minutes ?? "?"} phút`
              : "Báo trang bị chặn nhầm"}
          </p>
          {!moreTime && <p className="text-sm break-all">{r.subject}</p>}
          {moreTime && r.subject && r.subject !== "screen_time" && (
            <p className="text-sm">Lý do của bé: &ldquo;{r.subject}&rdquo;</p>
          )}
          <p className="text-sm text-muted-foreground">
            {formatVn(r.created_at)}
          </p>
        </div>
        <Badge
          variant="secondary"
          className={r.status === "pending" ? "bg-sun-soft" : undefined}
        >
          {STATUS[r.status] ?? r.status}
        </Badge>
      </div>
      {r.status === "pending" ? (
        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`reply-${r.id}`}>
              Lời nhắn cho bé (không bắt buộc)
            </Label>
            <Input
              id={`reply-${r.id}`}
              maxLength={500}
              value={reply}
              onChange={(e) => setReply(e.target.value)}
            />
          </div>
          {moreTime && (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`min-${r.id}`}>Số phút cho thêm (5–120)</Label>
              <Input
                id={`min-${r.id}`}
                type="number"
                min={5}
                max={120}
                value={minutes}
                onChange={(e) => setMinutes(e.target.value)}
                className="w-28"
              />
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => resolve("approved")} disabled={busy}>
              <Check aria-hidden /> Đồng ý
            </Button>
            <Button
              variant="outline"
              onClick={() => resolve("denied")}
              disabled={busy}
            >
              <X aria-hidden /> Từ chối
            </Button>
          </div>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">
          {r.reply ? `Lời nhắn: ${r.reply}. ` : ""}Xử lý lúc{" "}
          {formatVn(r.resolved_at)}
        </p>
      )}
    </li>
  )
}

export default function RequestsPage() {
  const { id } = useParams<{ id: string }>()
  const list = useLoad(
    () => api<KidRequest[]>(`/api/children/${id}/requests`),
    [id]
  )
  return (
    <Gate state={list}>
      {(items) =>
        items.length === 0 ? (
          <Empty
            title="Chưa có yêu cầu nào"
            hint="Khi bé xin thêm giờ hoặc báo trang bị chặn nhầm, yêu cầu hiện ở đây."
          />
        ) : (
          <ul className="flex flex-col gap-3">
            {[...items]
              .sort(
                (a, b) =>
                  Number(b.status === "pending") -
                    Number(a.status === "pending") || b.id - a.id
              )
              .map((r) => (
                <Item key={r.id} r={r} onDone={list.reload} />
              ))}
          </ul>
        )
      }
    </Gate>
  )
}
