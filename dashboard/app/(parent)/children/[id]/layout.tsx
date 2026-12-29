"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import Link from "next/link"
import { useParams, usePathname, useRouter } from "next/navigation"
import {
  AppWindow,
  Bell,
  ChartColumn,
  ChevronRight,
  ChevronsUpDown,
  House,
  Inbox,
  ListChecks,
  LogOut,
  Monitor,
  ScrollText,
  ShieldCheck,
  UserRound,
} from "lucide-react"
import { toast } from "sonner"
import { ChildContext, TasksContext } from "@/components/child-context"
import { Overview } from "@/components/shell/overview"
import { useParent } from "@/components/shell/parent-context"
import { Logo, SeenByChild } from "@/components/shell/brand"
import { ThemeSwitch } from "@/components/shell/theme-switch"
import { Gate } from "@/components/states"
import { Button } from "@/components/ui/button"
import { useLoad } from "@/hooks/use-load"
import { api, errText, send } from "@/lib/api"
import { isOnline, pausedDevices } from "@/lib/devices"
import { matchPreset, PRESETS } from "@/lib/presets"
import type {
  Child,
  Device,
  KidRequest,
  Policy,
  Report,
  Task,
} from "@/lib/types"
import { formatVn } from "@/lib/time"
import { cn } from "@/lib/utils"

// [route, label, description, icon, the child sees it on their own screen]
const NAV = [
  [
    "/apps",
    "Ứng dụng và khung giờ",
    "Số phút mỗi ngày, khung giờ và ứng dụng bị chặn",
    AppWindow,
    true,
  ],
  [
    "/web",
    "Lọc web",
    "Chặn trang web theo tên miền và theo nhóm nội dung",
    ShieldCheck,
    true,
  ],
  [
    "/reports",
    "Báo cáo",
    "Bé dùng máy bao lâu, mở ứng dụng và trang web nào",
    ChartColumn,
    true,
  ],
  [
    "/requests",
    "Yêu cầu của bé",
    "Bé xin thêm giờ hoặc báo trang bị chặn nhầm",
    Inbox,
    true,
  ],
  [
    "/tasks",
    "Nhiệm vụ",
    "Bé làm xong việc bạn giao thì được thưởng thêm giờ dùng máy",
    ListChecks,
    true,
  ],
  [
    "/remote",
    "Điều khiển từ xa",
    "Khóa, mở khóa, cho thêm giờ, ghép đôi máy. Bé được báo mỗi lệnh",
    Monitor,
    false,
  ],
  ["/profile", "Hồ sơ", "Mẫu luật theo tuổi và xóa dữ liệu", UserRound, false],
  ["/audit", "Nhật ký thay đổi", "Ai đã đổi gì và lúc nào", ScrollText, true],
] as const

const ROW =
  "flex h-9 shrink-0 items-center gap-2.5 rounded-lg px-3 text-sm whitespace-nowrap transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
const ROW_ON = "bg-foreground/8 font-medium text-foreground"
const ROW_OFF =
  "text-muted-foreground hover:bg-foreground/5 hover:text-foreground"
const ICON_BTN =
  "relative grid size-8 place-items-center rounded-lg text-muted-foreground transition-colors duration-150 hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"

export default function ChildLayout({
  children,
}: {
  children: React.ReactNode
}) {
  const { id } = useParams<{ id: string }>()
  const pathname = usePathname()
  const router = useRouter()
  const parent = useParent()
  const base = `/children/${id}`
  const child = useLoad(() => api<Child>(`/api/children/${id}`), [id, pathname])
  const policy = useLoad(
    () => api<Policy>(`/api/children/${id}/policy`),
    [id, pathname]
  )
  const today = useLoad(
    () => api<Report>(`/api/children/${id}/reports?range=day`),
    [id, pathname]
  )
  const week = useLoad(
    () => api<Report>(`/api/children/${id}/reports?range=week`),
    [id, pathname]
  )
  const devices = useLoad(
    () => api<Device[]>(`/api/children/${id}/devices`),
    [id, pathname]
  )
  const pending = useLoad(
    () => api<KidRequest[]>(`/api/children/${id}/requests?status=pending`),
    [id, pathname]
  )
  const tasks = useLoad(
    () => api<Task[]>(`/api/children/${id}/tasks`),
    [id, pathname]
  )
  const [now, setNow] = useState(() => Date.now())
  const r1 = child.reload,
    r2 = policy.reload,
    r3 = today.reload,
    r4 = week.reload,
    r5 = devices.reload,
    r6 = pending.reload,
    r7 = tasks.reload
  const reloadAll = useCallback(() => {
    setNow(Date.now())
    for (const r of [r1, r2, r3, r4, r5, r6, r7]) r()
  }, [r1, r2, r3, r4, r5, r6, r7])

  // pages change data (policy, requests, tasks, devices): the route is part of every load key, so moving
  // between pages refreshes the shell; plus a refresh every 30 s
  useEffect(() => {
    const t = setInterval(reloadAll, 30_000)
    return () => clearInterval(t)
  }, [reloadAll])

  const active = NAV.find(([s]) => pathname === base + s) ?? null
  useEffect(() => {
    if (!active) return
    const esc = (e: KeyboardEvent) => e.key === "Escape" && router.push(base)
    window.addEventListener("keydown", esc)
    return () => window.removeEventListener("keydown", esc)
  }, [active, base, router])

  async function toChild() {
    try {
      const r = await send<{ url: string }>(
        `/api/children/${id}/kid-link`,
        "POST"
      )
      router.push(new URL(r.url).pathname + new URL(r.url).search)
    } catch (e) {
      toast.error(errText(e))
    }
  }

  const live = (devices.data ?? []).filter((d) => !d.revoked)
  const lastSeen =
    live
      .map((d) => d.last_seen)
      .filter(Boolean)
      .sort()
      .at(-1) ?? null
  const online = live.some((d) => isOnline(d, now))
  const paused = pausedDevices(live, now)
  const nPending = pending.data?.length ?? 0
  const nDone = tasks.data?.filter((t) => t.status === "done").length ?? 0
  const badges: Record<string, number> = {
    "/requests": nPending,
    "/tasks": nDone,
  }
  const c = child.data
  const preset =
    policy.data && PRESETS.find((p) => p.key === matchPreset(policy.data!.body))

  // on a phone the sections scroll sideways: bring the current one into view
  const navRef = useRef<HTMLElement>(null)
  useEffect(() => {
    navRef.current
      ?.querySelector("[aria-current=page]")
      ?.scrollIntoView({ inline: "center", block: "nearest" })
  }, [pathname])

  return (
    <div className="min-h-dvh lg:pl-60">
      <aside
        className="bg-sidebar lg:fixed lg:inset-y-0 lg:left-0 lg:flex lg:w-60 lg:flex-col lg:border-r"
        aria-label="Các mục"
      >
        <div className="flex h-14 items-center justify-between gap-3 px-5">
          <Link
            href="/"
            className="rounded-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            aria-label="OGK, về danh sách các con"
          >
            <Logo />
          </Link>
          <button
            type="button"
            onClick={parent?.logout}
            className={cn(ICON_BTN, "lg:hidden")}
            aria-label="Đăng xuất"
          >
            <LogOut className="size-4" aria-hidden />
          </button>
        </div>

        <div className="flex min-h-0 flex-1 flex-col lg:overflow-y-auto">
          <Link
            href="/"
            title="Chọn bé khác"
            className="mx-2 mt-2 mb-4 hidden items-center gap-3 rounded-lg px-3 py-2 transition-colors duration-150 hover:bg-foreground/5 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none lg:flex"
          >
            <span className="min-w-0 flex-1">
              <span className="block truncate text-base font-semibold">
                {c ? `Bé ${c.nickname}` : "\u00a0"}
              </span>
              <span className="block truncate text-xs text-muted-foreground">
                {c && `${new Date().getFullYear() - c.birth_year} tuổi`}
                {policy.data &&
                  `, luật ${preset?.tone.toLowerCase() ?? "tùy chỉnh"}`}
              </span>
            </span>
            <ChevronsUpDown
              className="size-4 shrink-0 text-muted-foreground"
              aria-hidden
            />
          </Link>

          <nav
            ref={navRef}
            className="flex [scrollbar-width:none] gap-1 overflow-x-auto border-b px-2 pb-2 lg:flex-col lg:gap-0.5 lg:overflow-visible lg:border-b-0"
          >
            <Link
              href={base}
              aria-current={pathname === base ? "page" : undefined}
              className={cn(ROW, pathname === base ? ROW_ON : ROW_OFF)}
            >
              <House
                className="size-4 shrink-0"
                strokeWidth={1.75}
                aria-hidden
              />{" "}
              Tổng quan
            </Link>
            {NAV.map(([suffix, label, , Icon]) => {
              const current = pathname === base + suffix
              return (
                <Link
                  key={suffix}
                  href={base + suffix}
                  aria-current={current ? "page" : undefined}
                  className={cn(ROW, current ? ROW_ON : ROW_OFF)}
                >
                  <Icon
                    className="size-4 shrink-0"
                    strokeWidth={1.75}
                    aria-hidden
                  />
                  {label}
                  {badges[suffix] > 0 && (
                    <span className="ml-auto rounded-sm bg-sun-soft px-1.5 text-xs font-medium text-foreground tabular-nums">
                      {badges[suffix]}
                    </span>
                  )}
                </Link>
              )
            })}
          </nav>
        </div>

        <div className="hidden flex-col gap-3 p-3 lg:flex">
          <Button variant="outline" onClick={toChild}>
            Xem màn hình của bé
          </Button>
          <div className="flex items-center gap-2 px-2 text-xs text-muted-foreground">
            <span className="min-w-0 flex-1 truncate" title={parent?.email}>
              {parent?.email}
            </span>
            <button
              type="button"
              onClick={parent?.logout}
              className="underline-offset-4 hover:text-foreground hover:underline"
            >
              Đăng xuất
            </button>
          </div>
        </div>
      </aside>

      <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b bg-background px-4 sm:px-6 lg:px-8">
        <nav
          aria-label="Vị trí"
          className="flex min-w-0 flex-1 items-center gap-2 text-sm text-muted-foreground"
        >
          <Link href="/" className="hidden hover:text-foreground sm:inline">
            Các con
          </Link>
          <ChevronRight
            className="hidden size-3.5 shrink-0 sm:inline"
            aria-hidden
          />
          <Link
            href={base}
            className={cn(
              "truncate hover:text-foreground",
              !active && "font-medium text-foreground"
            )}
          >
            {c ? `Bé ${c.nickname}` : "\u00a0"}
          </Link>
          {active && (
            <>
              <ChevronRight className="size-3.5 shrink-0" aria-hidden />
              <span className="truncate font-medium text-foreground">
                {active[1]}
              </span>
            </>
          )}
        </nav>
        <span
          className="mr-2 hidden items-center gap-2 text-sm text-muted-foreground md:inline-flex"
          title={
            lastSeen ? `Đồng bộ lần cuối ${formatVn(lastSeen)}` : undefined
          }
        >
          <span
            className={cn(
              "size-2 rounded-full border border-foreground",
              online && "bg-foreground"
            )}
            aria-hidden
          />
          {online
            ? "Máy của bé đang bật"
            : lastSeen
              ? `Máy tắt hoặc mất mạng từ ${formatVn(lastSeen)}`
              : "Chưa ghép đôi máy"}
        </span>
        <Link
          href={`${base}/requests`}
          className={ICON_BTN}
          aria-label={`Yêu cầu đang chờ: ${nPending}`}
        >
          <Bell className="size-4" strokeWidth={1.75} aria-hidden />
          {nPending > 0 && (
            <span
              className="absolute top-1.5 right-1.5 size-2 rounded-full bg-sun ring-2 ring-background"
              aria-hidden
            />
          )}
        </Link>
        <ThemeSwitch />
      </header>

      <main className="mx-auto w-full max-w-[1240px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        {paused.length > 0 && (
          <div
            role="alert"
            className="mb-6 rounded-xl border border-destructive/40 bg-destructive/10 p-5"
          >
            <p className="font-semibold text-destructive">
              OGK đang tạm ngưng trên {paused.map((d) => d.name).join(", ")}
            </p>
            <p className="mt-1 max-w-3xl text-sm">
              Biểu tượng OGK trên máy bị tắt nhiều lần hoặc không mở được. OGK
              không kiểm soát khi bé không nhìn thấy biểu tượng, nên máy đang
              không đếm giờ, không khóa và không lọc web. OGK tự mở lại biểu
              tượng mỗi phút. Nếu báo này không mất, hãy khởi động lại máy và
              hỏi bé.
            </p>
          </div>
        )}
        <Gate state={child}>
          {(c) => (
            <ChildContext.Provider value={c}>
              {active ? (
                <div className="max-w-4xl" key={active[0]}>
                  <header className="mb-8">
                    <h1 className="text-2xl font-semibold">{active[1]}</h1>
                    <p className="mt-2 text-sm text-muted-foreground">
                      {active[2]}
                    </p>
                    {active[4] && <SeenByChild className="mt-2" />}
                  </header>
                  <TasksContext.Provider value={tasks}>
                    {children}
                  </TasksContext.Provider>
                </div>
              ) : policy.data && today.data && week.data ? (
                <Overview
                  base={base}
                  child={c}
                  policy={policy.data}
                  today={today.data}
                  week={week.data}
                  devices={devices.data ?? []}
                  pending={pending.data ?? []}
                  tasksDone={nDone}
                  reload={reloadAll}
                />
              ) : null}
            </ChildContext.Provider>
          )}
        </Gate>
        <Button
          variant="outline"
          onClick={toChild}
          className="mt-6 w-full lg:hidden"
        >
          Xem màn hình của bé
        </Button>
      </main>
    </div>
  )
}
