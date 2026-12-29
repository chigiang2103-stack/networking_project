"use client"

import { useState } from "react"
import { Check, Plus, Trash2, Undo2 } from "lucide-react"
import { toast } from "sonner"
import { useChild, useTasks } from "@/components/child-context"
import { Segmented } from "@/components/segmented"
import { Empty, Gate } from "@/components/states"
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
import { errText, send } from "@/lib/api"
import { offlineNote } from "@/lib/commands"
import { parseMinutes } from "@/lib/minutes"
import { PRESETS, recommended } from "@/lib/presets"
import { KIND, SUGGESTIONS } from "@/lib/tasks"
import { formatVn } from "@/lib/time"
import type { Task } from "@/lib/types"

const KINDS = Object.entries(KIND) as [Task["kind"], string][]

function NewTask({ onAdded }: { onAdded: () => void }) {
  const child = useChild()
  const band = recommended(child.birth_year)
  const [title, setTitle] = useState("")
  const [kind, setKind] = useState<Task["kind"]>("chore")
  const [minutes, setMinutes] = useState("15")
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function add(e: React.FormEvent) {
    e.preventDefault()
    if (!title.trim()) return setErr("Hãy viết việc cần làm")
    const m = parseMinutes(minutes, 5, 60)
    if (!m.ok) return setErr(m.error)
    setErr(null)
    setBusy(true)
    try {
      await send(`/api/children/${child.id}/tasks`, "POST", {
        title: title.trim(),
        kind,
        minutes: m.value,
      })
      toast.success("Đã giao, bé thấy nhiệm vụ trên trang của mình")
      setTitle("")
      onAdded()
    } catch (e) {
      setErr(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Nhiệm vụ mới</CardTitle>
        <CardDescription>
          Khi bạn xác nhận bé đã làm xong, số phút thưởng được cộng vào hạn mức
          của hôm đó. Khung giờ vẫn giữ nguyên.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-6">
        <div role="group" aria-labelledby="ideas-h">
          <p id="ideas-h" className="text-sm font-medium">
            Gợi ý cho {PRESETS.find((p) => p.key === band)!.label}
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {SUGGESTIONS[band].map(([t, m, k]) => (
              <Button
                key={t}
                type="button"
                size="sm"
                variant={title === t ? "default" : "outline"}
                aria-pressed={title === t}
                onClick={() => {
                  setTitle(t)
                  setKind(k)
                  setMinutes(String(m))
                }}
                className="h-auto max-w-full py-1.5 text-left whitespace-normal"
              >
                {t}
                <span className="shrink-0 opacity-70">+{m} phút</span>
              </Button>
            ))}
          </div>
        </div>
        <form onSubmit={add} noValidate className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="task-title">Việc cần làm</Label>
            <Input
              id="task-title"
              required
              maxLength={120}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>
          <div className="flex flex-wrap items-end gap-4">
            <div className="flex flex-col gap-1.5">
              <span aria-hidden className="text-sm leading-none font-medium">
                Loại
              </span>
              <Segmented
                label="Loại"
                options={KINDS}
                value={kind}
                onChange={setKind}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="task-min">Số phút thưởng (5–60)</Label>
              <Input
                id="task-min"
                type="number"
                inputMode="numeric"
                required
                min={5}
                max={60}
                value={minutes}
                onChange={(e) => setMinutes(e.target.value)}
                className="w-28"
              />
            </div>
            <Button type="submit" disabled={busy}>
              <Plus aria-hidden /> {busy ? "Đang giao…" : "Giao nhiệm vụ"}
            </Button>
          </div>
          {err && (
            <p role="alert" className="text-sm font-medium text-destructive">
              {err}
            </p>
          )}
        </form>
      </CardContent>
    </Card>
  )
}

function Item({ t, reload }: { t: Task; reload: () => void }) {
  const [busy, setBusy] = useState(false)
  const done = t.status === "done"

  /** approved = confirm, open = send back, nothing = delete */
  async function act(status?: "approved" | "open") {
    setBusy(true) // stays on after a success: the new list takes this item away
    try {
      const r = await send<{ delivered: boolean } | undefined>(
        `/api/tasks/${t.id}`,
        status ? "PATCH" : "DELETE",
        status && { status }
      )
      toast.success(
        status === "approved"
          ? `Thưởng ${t.minutes} phút: ${r?.delivered ? "đã gửi tới máy của bé" : offlineNote("add_minutes")}`
          : status
            ? "Đã trả nhiệm vụ lại cho bé làm tiếp"
            : "Đã xóa nhiệm vụ"
      )
    } catch (e) {
      toast.error(errText(e))
      setBusy(false)
    }
    reload()
  }

  return (
    <li className="flex flex-col gap-4 rounded-xl border bg-card p-5">
      <div>
        <p id={`task-${t.id}`} className="font-medium break-words">
          {t.title}
        </p>
        <p className="text-sm text-muted-foreground">
          {KIND[t.kind]}.{" "}
          {done
            ? `Bé báo xong lúc ${formatVn(t.done_at)}`
            : `Giao lúc ${formatVn(t.created_at)}`}
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          variant={done ? "default" : "outline"}
          disabled={busy}
          onClick={() => act("approved")}
          aria-describedby={`task-${t.id}`}
        >
          <Check aria-hidden /> Xác nhận, thưởng {t.minutes} phút
        </Button>
        <Button
          variant="outline"
          disabled={busy}
          onClick={() => act(done ? "open" : undefined)}
          aria-describedby={`task-${t.id}`}
        >
          {done ? (
            <>
              <Undo2 aria-hidden /> Chưa xong, làm lại
            </>
          ) : (
            <>
              <Trash2 aria-hidden /> Xóa
            </>
          )}
        </Button>
      </div>
    </li>
  )
}

function Group({
  id,
  title,
  children,
}: {
  id: string
  title: string
  children: React.ReactNode[]
}) {
  if (children.length === 0) return null
  return (
    <section aria-labelledby={id} className="flex flex-col gap-3">
      <h2 id={id} className="text-base font-semibold">
        {title}
      </h2>
      <ul className="flex flex-col gap-3">{children}</ul>
    </section>
  )
}

export default function TasksPage() {
  const tasks = useTasks()
  const of = (status: Task["status"]) =>
    (tasks.data ?? []).filter((t) => t.status === status)
  const items = (status: Task["status"]) =>
    of(status).map((t) => <Item key={t.id} t={t} reload={tasks.reload} />)

  return (
    <div className="flex flex-col gap-8">
      {/* what waits for an answer goes above the form, which fills a phone screen */}
      <Group id="t-done" title="Chờ bạn xác nhận">
        {items("done")}
      </Group>
      <NewTask onAdded={tasks.reload} />
      <Gate state={tasks}>
        {(all) =>
          all.length === 0 ? (
            <Empty
              title="Chưa có nhiệm vụ nào"
              hint="Chọn một gợi ý hoặc tự viết ở trên. Bé thấy nhiệm vụ trên trang của mình và bấm báo khi làm xong."
            />
          ) : (
            <>
              <Group id="t-open" title="Bé chưa làm xong">
                {items("open")}
              </Group>
              <Group id="t-paid" title="Đã thưởng">
                {of("approved").map((t) => (
                  <li
                    key={t.id}
                    className="flex flex-wrap items-baseline justify-between gap-x-4 text-sm text-muted-foreground"
                  >
                    <span className="min-w-0 break-words">{t.title}</span>
                    <span className="tabular-nums">
                      {t.minutes} phút, {formatVn(t.resolved_at)}
                    </span>
                  </li>
                ))}
              </Group>
            </>
          )
        }
      </Gate>
    </div>
  )
}
