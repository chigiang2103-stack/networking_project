"use client"

import { useEffect, useState } from "react"
import Link from "next/link"
import { usePathname, useRouter, useSearchParams } from "next/navigation"
import { ArrowLeft, BookOpen, ShieldQuestion } from "lucide-react"
import { AppBars, GroupBars, SiteBars } from "@/components/bar-list"
import { DayStrip, StripKey } from "@/components/day-strip"
import {
  AskTimeForm,
  CARD,
  ConsentCard,
  Mascot,
  MyRequests,
  MyTasks,
  Reopen,
  WrongBlockButton,
} from "@/components/kid"
import { Segmented } from "@/components/segmented"
import { Logo } from "@/components/shell/brand"
import { ThemeSwitch } from "@/components/shell/theme-switch"
import { WeekBars } from "@/components/week-bars"
import { useLoad } from "@/hooks/use-load"
import { useNow } from "@/hooks/use-now"
import { api, ApiError } from "@/lib/api"
import { groupStates } from "@/lib/groups"
import { dayState, vnMinute } from "@/lib/schedule"
import { kidTasks } from "@/lib/tasks"
import { formatMinutes, formatSeconds } from "@/lib/time"
import type { KidMe, KidRequest, Report, Task } from "@/lib/types"
import { cn } from "@/lib/utils"

const PAGES: Record<string, [string, string]> = {
  "/kid/luat": [
    "Luật nào đã thay đổi",
    "Mỗi lần bố mẹ đổi luật, em đều thấy ở đây",
  ],
  "/kid/quyen-rieng-tu": [
    "OGK làm gì?",
    "OGK ghi gì, không ghi gì, ai xem được",
  ],
}
const DOT = {
  open: "bg-brand",
  low: "bg-sun",
  closed: "bg-foreground/30",
} as const
const LINK =
  "inline-flex h-9 items-center gap-2 rounded-lg px-2 text-sm text-muted-foreground transition-colors duration-150 hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none sm:px-3"
const RANGES = [
  ["today", "Hôm nay"],
  ["week", "7 ngày"],
] as const

const kidApi = <T,>(path: string) =>
  api<T>(path).catch((e) => {
    throw e instanceof ApiError && e.status === 401
      ? new ApiError(401, "REOPEN")
      : e
  })

/** The very report bố mẹ see: same numbers, same lists, nothing left out (NT5). */
function KidReport() {
  const [range, setRange] = useState<"today" | "week">("today")
  const rep = useLoad(() => kidApi<Report>(`/api/kid/${range}`), [range])
  const r = rep.data
  return (
    <section className={CARD} aria-labelledby="k-rep">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="k-rep" className="font-kid text-xl font-semibold">
          Em đã dùng những gì
        </h2>
        <Segmented
          label="Khoảng thời gian"
          options={RANGES}
          value={range}
          onChange={setRange}
        />
      </div>
      {r ? (
        <div className="mt-6 flex flex-col gap-8">
          {r.range === "week" && <WeekBars days={r.days} />}
          <div className="grid gap-8 sm:grid-cols-2">
            <Part title="Ứng dụng">
              <AppBars rows={r.top_apps} empty="Chưa có ứng dụng nào." />
            </Part>
            <Part title="Trang web">
              <SiteBars rows={r.top_domains} empty="Chưa có trang web nào." />
            </Part>
            <Part title="Học, chơi và giải trí">
              <GroupBars rows={r.by_group} empty="Chưa có số liệu." />
            </Part>
            <Part title="Bị chặn">
              <p className="text-sm">
                {r.blocked.apps} lần mở ứng dụng, {r.blocked.domains} lần vào
                trang web
              </p>
            </Part>
          </div>
          <p className="text-sm text-muted-foreground">
            Bố mẹ xem đúng báo cáo này, không có gì khác.
          </p>
        </div>
      ) : (
        <p className="mt-4 text-sm text-muted-foreground">
          {rep.error
            ? "Chưa xem được lúc này, em thử lại sau nhé"
            : "Đang tải…"}
        </p>
      )}
    </section>
  )
}

function Part({
  title,
  children,
}: {
  title: string
  children: React.ReactNode
}) {
  return (
    <div>
      <h3 className="mb-3 text-sm font-semibold">{title}</h3>
      {children}
    </div>
  )
}

/** The child's day as a small scene: Cú Ốc stands at "now" on the same strip bố mẹ see. */
function KidDay({ k, now }: { k: KidMe; now: Date }) {
  const minute = vnMinute(now)
  const left =
    k.limit_sec === null ? null : Math.max(0, k.limit_sec - k.used_sec)
  const s = dayState(k.schedule_today, minute, left)
  const byQuota = left !== null && "minutes" in s && s.minutes * 60 + 59 >= left
  const [title, detail] =
    s.kind === "open"
      ? [
          `Em còn ${formatMinutes(s.minutes)}`,
          byQuota
            ? "Máy nhắc em lưu bài 10 phút trước khi hết giờ."
            : `Đến ${s.until} máy sẽ nghỉ, em nhớ lưu bài trước nhé.`,
        ]
      : s.kind === "wait"
        ? [
            `${s.opens} máy mở lại`,
            `Bây giờ là giờ nghỉ. Khi mở lại, em còn ${formatMinutes(s.minutes)}.`,
          ]
        : s.kind === "over"
          ? ["Máy nghỉ rồi", "Mai em dùng tiếp nhé."]
          : ["Em đã dùng hết giờ", "Cần làm bài thì em xin thêm giờ nhé."]
  return (
    <section className={cn(CARD, "sm:p-8")} aria-labelledby="k-time">
      <h1 id="k-time" className="text-base text-muted-foreground">
        Hôm nay em đã dùng gì, {k.nickname}?
      </h1>
      <p role="status" className="mt-2 font-kid text-4xl font-semibold">
        {title}
      </p>
      <p className="mt-1 text-base">{detail}</p>
      <div className="relative mt-6">
        <Sky row={k.schedule_today} minute={minute} />
        <DayStrip
          row={k.schedule_today}
          use={k.use_by_slot}
          minute={minute}
          marker={
            <Mascot
              asleep={s.kind !== "open" || undefined}
              className="size-14"
            />
          }
        />
      </div>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <p className="text-sm">
          Em đã dùng {formatSeconds(k.used_sec)}
          {k.limit_sec !== null
            ? ` trong ${formatSeconds(k.limit_sec)}`
            : ". Hôm nay bố mẹ bỏ giới hạn số phút"}
        </p>
        <StripKey who="em" />
      </div>
    </section>
  )
}

/** Moon over the hours of rest, sun over midday (not in Tối, where the owl sleeps); above the strip. */
function Sky({ row, minute }: { row: string; minute: number }) {
  const clear = (slot: number) => Math.abs(slot - minute / 30) > 5 // the owl is standing there
  const moon = (slot: number) =>
    row[slot] !== "1" &&
    clear(slot) && (
      <svg
        key={slot}
        viewBox="0 0 24 24"
        className="absolute top-3 size-6 -translate-x-1/2"
        style={{ left: `${(slot / 48) * 100}%` }}
      >
        <path
          d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z"
          fill="#8d9bc4"
        />
      </svg>
    )
  return (
    <div aria-hidden className="absolute inset-x-0 top-0 h-14">
      {moon(4)}
      {moon(45)}
      {row[24] === "1" && clear(24) && (
        <svg
          viewBox="0 0 32 32"
          className="absolute top-2 left-1/2 size-8 -translate-x-1/2 dark:hidden"
        >
          <circle cx="16" cy="16" r="7" fill="#eeb03c" />
          <path
            d="M16 2v4M16 26v4M2 16h4M26 16h4M6.1 6.1l2.8 2.8M23.1 23.1l2.8 2.8M6.1 25.9l2.8-2.8M23.1 8.9l2.8-2.8"
            stroke="#eeb03c"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
        </svg>
      )}
    </div>
  )
}

/** "Màn hình của bé": the child's own screen, in the same system as the parent's (NT1, NT3, NT5). */
export function KidStage({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  const router = useRouter()
  const token = useSearchParams().get("t") ?? ""
  // while /kid?t= is being traded for the cookie there is no session yet: ask nothing
  const me = useLoad(
    () => (token ? Promise.resolve(null) : kidApi<KidMe>("/api/kid/me")),
    [pathname, token]
  )
  const reqs = useLoad(
    () =>
      token ? Promise.resolve(null) : kidApi<KidRequest[]>("/api/kid/requests"),
    [pathname, token]
  )
  const tasks = useLoad(
    () => (token ? Promise.resolve(null) : kidApi<Task[]>("/api/kid/tasks")),
    [pathname, token]
  )
  const [parent, setParent] = useState(false)
  const now = useNow()
  const reloadMe = me.reload
  const reloadReqs = reqs.reload
  const reloadTasks = tasks.reload

  useEffect(() => {
    // a parent previewing this screen can switch back; a child alone gets no such button
    fetch("/api/auth/me", { credentials: "same-origin" }).then(
      (r) => setParent(r.ok),
      () => {}
    )
    const t = setInterval(() => {
      reloadMe()
      reloadReqs()
      reloadTasks()
    }, 30_000) // bố mẹ answer from their own screen
    return () => clearInterval(t)
  }, [reloadMe, reloadReqs, reloadTasks])

  const page = PAGES[pathname]
  useEffect(() => {
    if (!page) return
    const esc = (e: KeyboardEvent) => e.key === "Escape" && router.push("/kid")
    window.addEventListener("keydown", esc)
    return () => window.removeEventListener("keydown", esc)
  }, [page, router])

  if (token) return <>{children}</>
  if (me.error === "REOPEN")
    return (
      <div className="mx-auto max-w-md p-6 pt-24">
        <Reopen />
      </div>
    )
  const k = me.data
  const states = k
    ? groupStates(k.quota_groups, k.windows, k.groups_today, now)
    : []
  const myTasks = kidTasks(tasks.data ?? [], now)

  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-20 flex h-14 items-center gap-1 border-b bg-background px-4 sm:px-6">
        <Link
          href="/kid"
          className="mr-auto rounded-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
          aria-label="Màn hình chính của em"
        >
          <Logo />
        </Link>
        {parent && k && (
          <Link href={`/children/${k.id}`} className={LINK}>
            <ArrowLeft className="size-4" strokeWidth={1.75} aria-hidden />
            <span className="whitespace-nowrap">
              <span className="sm:hidden">Phụ huynh</span>
              <span className="hidden sm:inline">Trang phụ huynh</span>
            </span>
          </Link>
        )}
        <Link
          href="/kid/quyen-rieng-tu"
          className={LINK}
          aria-label="OGK làm gì?"
          aria-current={pathname === "/kid/quyen-rieng-tu" ? "page" : undefined}
        >
          <ShieldQuestion className="size-4" strokeWidth={1.75} aria-hidden />
          <span className="hidden sm:inline">OGK làm gì?</span>
        </Link>
        <Link
          href="/kid/luat"
          className={LINK}
          aria-label="Luật nào đã thay đổi"
          aria-current={pathname === "/kid/luat" ? "page" : undefined}
        >
          <BookOpen className="size-4" strokeWidth={1.75} aria-hidden />
          <span className="hidden sm:inline">Luật</span>
        </Link>
        <ThemeSwitch className="ml-1" />
      </header>

      <main className="mx-auto w-full max-w-[1080px] px-4 py-6 sm:px-6 lg:py-8">
        {page ? (
          <div className="mx-auto max-w-2xl">
            <Link
              href="/kid"
              className="inline-flex h-9 items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground"
            >
              <ArrowLeft className="size-4" aria-hidden /> Về màn hình chính
            </Link>
            <h1 className="mt-4 font-kid text-2xl font-semibold">{page[0]}</h1>
            <p className="mt-1 mb-6 text-base text-muted-foreground">
              {page[1]}
            </p>
            {children}
          </div>
        ) : (
          k && (
            <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_360px] lg:grid-rows-[auto_1fr]">
              <KidDay k={k} now={now} />
              <aside
                className="flex min-w-0 flex-col gap-6 lg:row-span-2"
                aria-label="Quyền và yêu cầu của em"
              >
                {!k.consent_at && (
                  <ConsentCard nickname={k.nickname} onDone={me.reload} />
                )}
                {myTasks.length > 0 && (
                  <MyTasks items={myTasks} reload={tasks.reload} />
                )}
                <section className={CARD} aria-labelledby="k-ask">
                  <h2 id="k-ask" className="font-kid text-xl font-semibold">
                    Xin thêm giờ
                  </h2>
                  <div className="mt-4 flex flex-col gap-4">
                    <AskTimeForm
                      disabled={!k.has_device}
                      onSent={reqs.reload}
                    />
                    <WrongBlockButton
                      disabled={!k.has_device}
                      onSent={reqs.reload}
                    />
                    {!k.has_device && (
                      <p className="text-sm text-muted-foreground">
                        Máy của em chưa được ghép đôi với bố mẹ nên chưa gửi
                        được.
                      </p>
                    )}
                    {reqs.data && reqs.data.length > 0 && (
                      <MyRequests items={reqs.data} bare />
                    )}
                  </div>
                </section>
                <section className={CARD} aria-labelledby="k-rights">
                  <h2 id="k-rights" className="font-kid text-xl font-semibold">
                    Từng nhóm hôm nay
                  </h2>
                  {states.length ? (
                    <ul className="mt-2 -mb-2 divide-y text-base">
                      {states.map((s) => (
                        <li
                          key={s.group}
                          className="flex items-start justify-between gap-4 py-3"
                        >
                          <span>
                            {s.label}
                            <span className="block text-xs text-muted-foreground">
                              {s.rule}
                            </span>
                          </span>
                          <span className="flex shrink-0 items-center gap-2 text-sm tabular-nums">
                            <span
                              className={cn("size-2 rounded-full", DOT[s.tone])}
                              aria-hidden
                            />
                            {s.text === "Ngoài giờ" ? "Đang đóng" : s.text}
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-sm text-muted-foreground">
                      Hôm nay không có giới hạn riêng cho nhóm nào.
                    </p>
                  )}
                </section>
              </aside>
              <KidReport />
            </div>
          )
        )}
      </main>
    </div>
  )
}
