"use client"

import { useState } from "react"
import Link from "next/link"
import { ChevronRight, Plus } from "lucide-react"
import { toast } from "sonner"
import { DayStrip } from "@/components/day-strip"
import { PasswordForm } from "@/components/password-form"
import { TopBar } from "@/components/shell/top-bar"
import { Empty, Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useLoad } from "@/hooks/use-load"
import { useNow } from "@/hooks/use-now"
import { api, errText, send } from "@/lib/api"
import { pausedDevices } from "@/lib/devices"
import { dayState, vnMinute, vnSlot } from "@/lib/schedule"
import { formatMinutes } from "@/lib/time"
import type { Child, Device, Policy, Report } from "@/lib/types"
import { cn } from "@/lib/utils"

type Row = {
  child: Child
  policy: Policy
  today: Report
  devices: Device[]
}

/** One line per child, with that child's day drawn on it. */
function ChildRow({ child, policy, today, devices }: Row) {
  const now = useNow()
  const minute = vnMinute(now)
  const row = policy.body.schedule[vnSlot(now).day] ?? ""
  const paused = pausedDevices(devices, now.getTime()).length > 0
  const limit = today.limit_today_sec
  const used = today.days.at(-1)?.used_sec ?? 0
  const s = dayState(
    row,
    minute,
    limit === null ? null : Math.max(0, limit - used)
  )
  const text = {
    open: `Còn ${formatMinutes("minutes" in s ? s.minutes : 0)}`,
    wait: `Mở lại lúc ${"opens" in s ? s.opens : ""}`,
    over: "Đã qua giờ dùng máy",
    spent: "Đã dùng hết hôm nay",
  }[s.kind]
  return (
    <li>
      <Link
        href={`/children/${child.id}`}
        className="group block px-5 py-5 transition-colors duration-150 first:rounded-t-xl last:rounded-b-xl hover:bg-muted/60 focus-visible:bg-muted focus-visible:outline-none"
      >
        <span className="flex items-baseline gap-3">
          <span className="min-w-0 truncate text-base font-semibold">
            Bé {child.nickname}
          </span>
          <span className="shrink-0 text-sm text-muted-foreground">
            {now.getFullYear() - child.birth_year} tuổi
          </span>
          <span
            className={cn(
              "ml-auto shrink-0 text-sm tabular-nums",
              paused && "font-medium text-destructive"
            )}
          >
            {paused ? "OGK đang tạm ngưng" : text}
          </span>
          <ChevronRight
            className="size-4 shrink-0 self-center text-muted-foreground"
            aria-hidden
          />
        </span>
        <span className="mt-4 block">
          <DayStrip
            row={row}
            use={today.use_by_slot}
            minute={minute}
            size="sm"
          />
        </span>
      </Link>
    </li>
  )
}

export default function ChildrenPage() {
  const list = useLoad(async () => {
    const children = await api<Child[]>("/api/children")
    return Promise.all(
      children.map(async (child): Promise<Row> => {
        const [policy, today, devices] = await Promise.all([
          api<Policy>(`/api/children/${child.id}/policy`),
          api<Report>(`/api/children/${child.id}/reports?range=day`),
          api<Device[]>(`/api/children/${child.id}/devices`),
        ])
        return { child, policy, today, devices }
      })
    )
  }, [])
  const [nickname, setNickname] = useState("")
  const [year, setYear] = useState("")
  const [busy, setBusy] = useState(false)
  const thisYear = new Date().getFullYear()

  async function add(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      await send<Child>("/api/children", "POST", {
        nickname: nickname.trim(),
        birth_year: Number(year),
      })
      setNickname("")
      setYear("")
      list.reload()
      toast.success("Đã thêm bé")
    } catch (err) {
      toast.error(errText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-dvh">
      <TopBar />
      <main className="mx-auto flex w-full max-w-3xl flex-col gap-12 px-4 py-10 sm:px-6 lg:py-16">
        <section aria-labelledby="kids-h">
          <h1 id="kids-h" className="text-2xl font-semibold">
            Hôm nay của các con
          </h1>
          <p className="mt-2 mb-6 text-sm text-muted-foreground">
            Phần xanh là giờ được dùng máy, vạch đứng là bây giờ. Chọn một bé để
            xem báo cáo, trả lời yêu cầu và chỉnh luật.
          </p>
          <Gate state={list}>
            {(rows) =>
              rows.length === 0 ? (
                <Empty
                  title="Chưa có bé nào"
                  hint="Thêm biệt danh và năm sinh của bé ở dưới, rồi tạo mã ghép đôi cho máy tính của bé."
                />
              ) : (
                <ul className="divide-y rounded-xl border bg-card">
                  {rows.map((r) => (
                    <ChildRow key={r.child.id} {...r} />
                  ))}
                </ul>
              )
            }
          </Gate>
        </section>

        <section aria-labelledby="add-h">
          <h2 id="add-h" className="text-base font-semibold">
            Thêm bé
          </h2>
          <form
            onSubmit={add}
            className="mt-4 grid gap-4 sm:grid-cols-[1fr_8rem_auto] sm:items-end"
            aria-labelledby="add-h"
          >
            <div className="flex flex-col gap-2">
              <Label htmlFor="nick">Biệt danh</Label>
              <Input
                id="nick"
                required
                maxLength={40}
                value={nickname}
                onChange={(e) => setNickname(e.target.value)}
              />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="year">Năm sinh</Label>
              <Input
                id="year"
                type="number"
                inputMode="numeric"
                required
                min={thisYear - 17}
                max={thisYear}
                value={year}
                onChange={(e) => setYear(e.target.value)}
              />
            </div>
            <Button type="submit" disabled={busy}>
              <Plus aria-hidden /> Thêm
            </Button>
          </form>
        </section>

        <section aria-labelledby="pw-h" className="border-t pt-8">
          <h2 id="pw-h" className="mb-4 text-base font-semibold">
            Mật khẩu của bạn
          </h2>
          <PasswordForm />
        </section>
      </main>
    </div>
  )
}
