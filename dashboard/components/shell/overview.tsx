"use client"

import { useState } from "react"
import Link from "next/link"
import {
  Check,
  Coffee,
  Infinity as NoLimit,
  Lock,
  LockOpen,
  X,
  type LucideIcon,
} from "lucide-react"
import { toast } from "sonner"
import { AppBars } from "@/components/bar-list"
import { DayStrip, StripKey } from "@/components/day-strip"
import { Button } from "@/components/ui/button"
import { WeekBars } from "@/components/week-bars"
import { useNow } from "@/hooks/use-now"
import { errText, send } from "@/lib/api"
import { offlineNote } from "@/lib/commands"
import { groupStates } from "@/lib/groups"
import { dayState, slotLabel, vnMinute, vnSlot } from "@/lib/schedule"
import { formatMinutes, formatSeconds, shortDuration } from "@/lib/time"
import type { Child, Device, KidRequest, Policy, Report } from "@/lib/types"
import { cn } from "@/lib/utils"

const CARD = "rounded-xl border bg-card"
const LINK =
  "text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
const DOT = {
  open: "bg-brand",
  low: "bg-sun",
  closed: "bg-foreground/30",
} as const

type Props = {
  base: string
  child: Child
  policy: Policy
  today: Report
  week: Report
  devices: Device[]
  pending: KidRequest[]
  tasksDone: number
  reload: () => void
}

/** Tổng quan: what the computer allows right now, drawn on today's 24 hours; then what needs an answer. */
export function Overview(p: Props) {
  const { base, child, policy, today, week } = p
  const now = useNow()
  const minute = vnMinute(now)
  const { day } = vnSlot(now)
  const row = policy.body.schedule[day] ?? ""
  const used = today.days.at(-1)?.used_sec ?? 0
  const limit = today.limit_today_sec
  const state = dayState(
    row,
    minute,
    limit === null ? null : Math.max(0, limit - used)
  )
  const opens = (policy.body.schedule[(day + 1) % 7] ?? "").indexOf("1")
  const tomorrow =
    opens < 0
      ? "Ngày mai không có giờ dùng máy."
      : `Mai máy mở lại lúc ${slotLabel(opens)}.`
  const [title, detail] =
    state.kind === "open"
      ? [
          `Còn ${formatMinutes(state.minutes)}`,
          `Bé ${child.nickname} đang trong giờ dùng máy, đến ${state.until}.`,
        ]
      : state.kind === "wait"
        ? [
            `Mở lại lúc ${state.opens}`,
            `Đang ngoài giờ dùng máy. Khi mở lại, bé ${child.nickname} còn ${formatMinutes(state.minutes)}.`,
          ]
        : state.kind === "over"
          ? ["Đã qua giờ dùng máy", tomorrow]
          : ["Đã dùng hết hôm nay", tomorrow]
  const study = today.by_group.find((g) => g.group === "education")?.pct
  const q = policy.body.quota
  const groups = groupStates(q.groups, q.windows, today.groups_today, now)

  return (
    <div className="flex flex-col gap-6">
      <section className={cn(CARD, "p-5 sm:p-8")} aria-labelledby="ov-h">
        <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-6">
          <div>
            <h1 id="ov-h" className="text-4xl font-semibold tracking-[-0.02em]">
              {title}
            </h1>
            <p className="mt-2 text-base text-muted-foreground">{detail}</p>
          </div>
          <dl className="flex flex-wrap gap-x-8 gap-y-3 text-sm">
            <Fact name="Đã dùng" value={formatSeconds(used)} />
            <Fact
              name="Hạn mức hôm nay"
              value={limit === null ? "Không giới hạn" : formatSeconds(limit)}
            />
            {study !== undefined && used > 0 && (
              <Fact name="Học tập" value={`${study}%`} />
            )}
          </dl>
        </div>
        <div className="mt-6">
          <DayStrip row={row} use={today.use_by_slot} minute={minute} />
        </div>
        <div className="mt-4">
          <StripKey who="bé" />
        </div>
      </section>

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
        <aside className="flex min-w-0 flex-col gap-6 md:grid md:grid-cols-2 md:items-start xl:order-last xl:flex xl:items-stretch">
          <Requests {...p} />
          {p.tasksDone > 0 && (
            <section className={cn(CARD, "p-5")} aria-labelledby="ov-task">
              <div className="flex items-baseline justify-between gap-4">
                <h2 id="ov-task" className="text-base font-semibold">
                  Nhiệm vụ
                </h2>
                <Link href={`${base}/tasks`} className={LINK}>
                  Xem và xác nhận
                </Link>
              </div>
              <p className="mt-2 text-sm text-muted-foreground">
                Bé báo đã làm xong {p.tasksDone} nhiệm vụ, đang chờ bạn xác
                nhận.
              </p>
            </section>
          )}
          <Commands {...p} />
        </aside>

        <div className="flex min-w-0 flex-col gap-6">
          <section className={cn(CARD, "p-5")} aria-labelledby="ov-week">
            <div className="mb-6 flex items-baseline justify-between gap-4">
              <h2 id="ov-week" className="text-base font-semibold">
                7 ngày qua
              </h2>
              <p className="text-sm text-muted-foreground tabular-nums">
                Tổng{" "}
                {shortDuration(week.days.reduce((s, d) => s + d.used_sec, 0))}
              </p>
            </div>
            <WeekBars days={week.days} />
          </section>

          <div className="grid gap-6 md:grid-cols-2">
            <section className={cn(CARD, "p-5")} aria-labelledby="ov-top">
              <div className="mb-4 flex items-baseline justify-between gap-4">
                <h2 id="ov-top" className="text-base font-semibold">
                  Dùng nhiều hôm nay
                </h2>
                <Link href={`${base}/reports`} className={LINK}>
                  Báo cáo
                </Link>
              </div>
              <AppBars
                rows={today.top_apps.slice(0, 5)}
                empty="Máy của bé chưa gửi số liệu hôm nay."
              />
            </section>

            <section className={cn(CARD, "p-5")} aria-labelledby="ov-win">
              <div className="mb-2 flex items-baseline justify-between gap-4">
                <h2 id="ov-win" className="text-base font-semibold">
                  Giới hạn theo nhóm
                </h2>
                <Link href={`${base}/apps`} className={LINK}>
                  Chỉnh
                </Link>
              </div>
              {groups.length ? (
                <ul className="divide-y text-sm">
                  {groups.map((s) => (
                    <li
                      key={s.group}
                      className="flex items-start justify-between gap-4 py-3 last:pb-0"
                    >
                      <span>
                        {s.label}
                        <span className="block text-xs text-muted-foreground">
                          {s.rule}
                        </span>
                      </span>
                      <span className="flex shrink-0 items-center gap-2 tabular-nums">
                        <span
                          className={cn("size-2 rounded-full", DOT[s.tone])}
                          aria-hidden
                        />
                        {s.text}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-sm text-muted-foreground">
                  Chưa đặt giới hạn cho nhóm nào. Bạn có thể đặt số phút hoặc
                  khung giờ riêng cho trò chơi, giải trí, mạng xã hội.
                </p>
              )}
            </section>
          </div>
        </div>
      </div>

      <p className="text-sm text-muted-foreground">
        {policy.body.domains.safesearch
          ? "Đang lọc web và kết quả tìm kiếm."
          : "Đang lọc web."}{" "}
        OGK không chụp màn hình và không đọc tin nhắn.
      </p>
    </div>
  )
}

function Fact({ name, value }: { name: string; value: string }) {
  return (
    <div>
      <dt className="text-muted-foreground">{name}</dt>
      <dd className="mt-1 text-xl font-medium tabular-nums">{value}</dd>
    </div>
  )
}

type CmdType = "take_break" | "lift_limit" | "lock_now" | "unlock"
const CMDS: [CmdType, string, string, LucideIcon][] = [
  ["lock_now", "Khóa máy", "Bé được nhắc trước vài giây", Lock],
  ["unlock", "Mở khóa", "Mở lại máy ngay", LockOpen],
  ["take_break", "Nghỉ 15 phút", "Khóa rồi tự mở lại", Coffee],
  ["lift_limit", "Bỏ giới hạn hôm nay", "Khung giờ vẫn giữ nguyên", NoLimit],
]

function Commands({ base, devices, reload }: Props) {
  const device = [...devices]
    .filter((d) => !d.revoked)
    .sort((a, b) => (b.last_seen ?? "").localeCompare(a.last_seen ?? ""))[0]

  async function command(type: CmdType, label: string) {
    if (!device) return
    try {
      const body = type === "take_break" ? { type, minutes: 15 } : { type }
      const r = await send<{ delivered: boolean }>(
        `/api/devices/${device.id}/commands`,
        "POST",
        body
      )
      toast.success(
        r.delivered
          ? `${label}: đã gửi tới máy của bé`
          : `${label}: ${offlineNote(type)}`
      )
      reload()
    } catch (e) {
      toast.error(errText(e))
    }
  }

  return (
    <section className={CARD} aria-labelledby="ov-cmd">
      <div className="p-5 pb-3">
        <h2 id="ov-cmd" className="text-base font-semibold">
          Điều khiển máy
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {device ? (
            <>{device.name}. Bé thấy thông báo mỗi khi bạn gửi lệnh.</>
          ) : (
            <>
              Chưa có máy nào được ghép đôi.{" "}
              <Link
                href={`${base}/remote`}
                className="text-foreground underline underline-offset-4"
              >
                Ghép đôi máy
              </Link>
            </>
          )}
        </p>
      </div>
      {device && (
        <ul className="px-2 pb-2">
          {CMDS.map(([type, label, hint, Icon]) => (
            <li key={type}>
              <button
                type="button"
                onClick={() => command(type, label)}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left transition-colors duration-150 hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              >
                <Icon
                  className="size-4 shrink-0 text-muted-foreground"
                  strokeWidth={1.75}
                  aria-hidden
                />
                <span>
                  <span className="block text-sm font-medium">{label}</span>
                  <span className="block text-xs text-muted-foreground">
                    {hint}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Requests({ base, child, pending, reload }: Props) {
  const [busy, setBusy] = useState(false)
  const req = pending[0]

  async function resolve(r: KidRequest, status: "approved" | "denied") {
    setBusy(true)
    try {
      await send(`/api/requests/${r.id}`, "PATCH", { status })
      toast.success(
        status === "approved"
          ? `Đã duyệt. Máy của bé ${child.nickname} sẽ nhận khi có mạng`
          : "Đã từ chối yêu cầu"
      )
      reload()
    } catch (e) {
      toast.error(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className={cn(CARD, "p-5")} aria-labelledby="ov-req">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="ov-req" className="text-base font-semibold">
          Yêu cầu của bé
        </h2>
        <Link href={`${base}/requests`} className={LINK}>
          {pending.length > 1 ? `Xem cả ${pending.length}` : "Xem tất cả"}
        </Link>
      </div>
      {req ? (
        <div className="mt-4 rounded-lg bg-sun-soft p-4">
          <p className="font-medium">
            {req.type === "more_time"
              ? `Xin thêm ${req.minutes} phút`
              : `Mở lại trang ${req.subject}`}
          </p>
          {req.type === "more_time" && req.subject !== "screen_time" && (
            <p className="mt-1 text-sm">&ldquo;{req.subject}&rdquo;</p>
          )}
          <div className="mt-4 flex gap-2">
            <Button
              size="sm"
              disabled={busy}
              onClick={() => resolve(req, "approved")}
            >
              <Check aria-hidden /> Duyệt
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={() => resolve(req, "denied")}
            >
              <X aria-hidden /> Từ chối
            </Button>
          </div>
        </div>
      ) : (
        <p className="mt-2 text-sm text-muted-foreground">
          Chưa có yêu cầu nào. Khi bé xin thêm giờ hoặc báo trang bị chặn nhầm,
          yêu cầu hiện ở đây.
        </p>
      )}
    </section>
  )
}
