"use client"

import { useEffect, useState } from "react"
import Link from "next/link"
import { usePathname, useRouter, useSearchParams } from "next/navigation"
import { BookOpen, Palette, ShieldQuestion, X } from "lucide-react"
import { GroupBars } from "@/components/group-bars"
import { AskTimeForm, ConsentCard, MyRequests, Reopen, TimeRing, WrongBlockButton } from "@/components/kid"
import { SlotBars } from "@/components/day-ribbon"
import { ThemeCustomizer } from "@/components/glass/theme"
import { useLoad } from "@/hooks/use-load"
import { api, ApiError } from "@/lib/api"
import { groupStates } from "@/lib/groups"
import { vnSlot } from "@/lib/schedule"
import { formatSeconds, shortDuration } from "@/lib/time"
import type { KidMe, KidRequest, Report } from "@/lib/types"
import { cn } from "@/lib/utils"

const DRAWERS: Record<string, [string, string]> = {
  "/kid/luat": ["Luật nào đã thay đổi", "Mỗi lần Bố/Mẹ đổi luật, em đều thấy ở đây"],
  "/kid/quyen-rieng-tu": ["Phần mềm này làm gì?", "OGK ghi gì, không ghi gì, ai xem được"],
}

const kidApi = <T,>(path: string) =>
  api<T>(path).catch((e) => {
    throw e instanceof ApiError && e.status === 401 ? new ApiError(401, "REOPEN") : e
  })

function Report_({ disabled }: { disabled?: boolean }) {
  const [range, setRange] = useState<"today" | "week">("today")
  const rep = useLoad(() => kidApi<Report>(`/api/kid/${range}`), [range])
  return (
    <section className="g-card g-sheen" aria-labelledby="k-rep">
      <div className="g-k">
        <span id="k-rep">Báo cáo của con</span>
        <div role="group" aria-label="Khoảng thời gian" className="flex gap-1">
          {(["today", "week"] as const).map((r) => (
            <button key={r} type="button" disabled={disabled} aria-pressed={range === r} onClick={() => setRange(r)} className={cn("min-h-8 rounded-full px-3 text-xs font-bold", range === r ? "bg-[var(--ink)] text-[rgb(var(--glass-rgb))]" : "")}>
              {r === "today" ? "Hôm nay" : "Tuần này"}
            </button>
          ))}
        </div>
      </div>
      {rep.data ? (
        <div className="mt-3 flex flex-col gap-3 text-[15px]">
          <GroupBars rows={rep.data.by_group} />
          {rep.data.top_apps.length > 0 && (
            <p className="text-sm text-[var(--ink-muted)]">Dùng nhiều: {rep.data.top_apps.slice(0, 3).map((a) => `${a.subject} (${shortDuration(a.duration_sec)})`).join(", ")}</p>
          )}
          <p className="text-sm text-[var(--ink-muted)]">
            Bị chặn: {rep.data.blocked.apps} lần ứng dụng, {rep.data.blocked.domains} lần trang web. Bố/Mẹ xem đúng báo cáo này.
          </p>
        </div>
      ) : (
        <p className="g-sub">Đang tải…</p>
      )}
    </section>
  )
}

/** "Máy của Trẻ (Agent)": the child's own screen on the same glass stage (NT1, NT3, NT5). */
export function KidStage({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  const router = useRouter()
  const token = useSearchParams().get("t") ?? ""
  // while /kid?t= is being traded for the cookie there is no session yet: ask nothing
  const me = useLoad(() => (token ? Promise.resolve(null) : kidApi<KidMe>("/api/kid/me")), [pathname, token])
  const reqs = useLoad(() => (token ? Promise.resolve(null) : kidApi<KidRequest[]>("/api/kid/requests")), [pathname, token])
  const [themeOpen, setThemeOpen] = useState(false)
  const [parent, setParent] = useState(false)
  const [{ day, slot }] = useState(() => vnSlot(new Date()))
  const reloadMe = me.reload
  const reloadReqs = reqs.reload

  useEffect(() => {
    // a parent previewing this screen can switch back; a child alone gets no such button
    fetch("/api/auth/me", { credentials: "same-origin" }).then((r) => setParent(r.ok), () => {})
    const t = setInterval(() => {
      reloadMe()
      reloadReqs()
    }, 30_000) // Bố/Mẹ answer from their own screen
    return () => clearInterval(t)
  }, [reloadMe, reloadReqs])

  const drawer = DRAWERS[pathname]
  useEffect(() => {
    if (!drawer) return
    const esc = (e: KeyboardEvent) => e.key === "Escape" && router.push("/kid")
    window.addEventListener("keydown", esc)
    return () => window.removeEventListener("keydown", esc)
  }, [drawer, router])

  if (token) return <>{children}</>
  if (me.error === "REOPEN") return <div className="mx-auto max-w-md p-6 pt-24">{<Reopen />}</div>
  const k = me.data
  const states = k ? groupStates(k.quota_groups, k.windows, k.groups_today, new Date()) : []

  return (
    <>
      <header className="g-header" style={{ left: "calc(48 * var(--u))" }}>
        <div>
          <p className="g-hello">
            <span className="g-pulse" aria-hidden /> Chế độ Máy của Trẻ · Công khai
          </p>
          <p className="g-title">{k ? `Xin chào, ${k.nickname}` : " "}</p>
        </div>
        <div className="g-tools">
          {parent && k && (
            <div className="g-seg g-glass" role="group" aria-label="Chế độ xem">
              <Link href={`/children/${k.id}`} aria-pressed="false">
                App Phụ huynh
              </Link>
              <button type="button" aria-pressed="true">
                Máy của Trẻ (Agent)
              </button>
            </div>
          )}
          <Link href="/kid/quyen-rieng-tu" className="g-btn g-glass" style={{ height: "calc(52 * var(--u))" }}>
            <ShieldQuestion aria-hidden /> Phần mềm này làm gì?
          </Link>
          <Link href="/kid/luat" className="g-tool g-glass" aria-label="Luật nào đã thay đổi">
            <BookOpen aria-hidden />
          </Link>
          <button type="button" className="g-tool g-glass" aria-label="Màu và kính" onClick={() => setThemeOpen(!themeOpen)}>
            <Palette aria-hidden />
          </button>
        </div>
      </header>
      {themeOpen && <ThemeCustomizer onClose={() => setThemeOpen(false)} />}

      {k && (
        <>
          <section className="g-kid-main g-hide-under-drawer" aria-labelledby="k-time">
            <h1 id="k-time" className="sr-only">
              Thời gian dùng máy hôm nay
            </h1>
            <div className="g-kid-ring">
              <TimeRing usedSec={k.used_sec} limitSec={k.limit_sec} />
            </div>
            <p className="g-blurb" style={{ width: "auto", textAlign: "center" }}>
              Em đã dùng <b className="text-[var(--ink)]">{formatSeconds(k.used_sec)}</b>
              {k.limit_sec != null ? <> trong {formatSeconds(k.limit_sec)}. Nhắc lưu bài trước 10 phút.</> : ". Hôm nay Bố/Mẹ bỏ giới hạn giờ."}
            </p>
            <div className="mt-5 w-full">
              <SlotBars row={k.schedule_today} current={slot} onInk className="h-12" />
              <div aria-hidden className="mt-4 flex justify-between text-sm text-[var(--ink-muted)]">
                <span>Nửa đêm</span>
                <span>Sáng</span>
                <span>Trưa</span>
                <span>Tối</span>
                <span>Nửa đêm</span>
              </div>
              <p className="mt-2 text-center font-semibold">{k.schedule_today[slot] === "1" ? "Bây giờ em được dùng máy" : "Bây giờ là giờ nghỉ"}</p>
              <span className="sr-only">Hôm nay là ngày thứ {day + 1} trong tuần</span>
            </div>
          </section>

          <aside className="g-rail g-kid-rail" aria-label="Quyền và yêu cầu của em">
            {!k.consent_at && <ConsentCard nickname={k.nickname} onDone={me.reload} />}
            <section className="g-card g-sheen" aria-labelledby="k-rights">
              <p id="k-rights" className="g-k">
                Quyền hôm nay của con
              </p>
              {states.length ? (
                <div className="g-pills">
                  {states.map((s) => (
                    <div key={s.group} className="g-pill" title={s.rule}>
                      <i className={s.tone} aria-hidden /> {s.label}
                      <span className="s">{s.text === "Ngoài giờ" ? "Đang đóng" : s.text}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="g-sub">Hôm nay không có giới hạn riêng cho nhóm nào.</p>
              )}
            </section>
            <section className="g-card g-sheen" aria-labelledby="k-ask">
              <p id="k-ask" className="g-k">
                Xin thêm giờ
              </p>
              <div className="mt-3 flex flex-col gap-3">
                <AskTimeForm disabled={!k.has_device} onSent={reqs.reload} />
                <WrongBlockButton disabled={!k.has_device} onSent={reqs.reload} />
                {!k.has_device && <p className="g-sub">Máy của em chưa được ghép đôi với Bố/Mẹ nên chưa gửi được.</p>}
                {reqs.data && reqs.data.length > 0 && <MyRequests items={reqs.data} bare />}
              </div>
            </section>
            <Report_ />
          </aside>
        </>
      )}

      {drawer && (
        <section className="g-drawer" style={{ left: "calc(48 * var(--u))" }} role="dialog" aria-modal="false" aria-labelledby="k-drawer-h" data-lenis-prevent>
          <div className="g-drawer-head">
            <div>
              <h2 id="k-drawer-h">{drawer[0]}</h2>
              <p>{drawer[1]}</p>
            </div>
            <Link href="/kid" className="g-tool g-glass" style={{ width: 44, height: 44 }} aria-label="Đóng">
              <X aria-hidden />
            </Link>
          </div>
          <div className="g-drawer-body">{children}</div>
        </section>
      )}
    </>
  )
}
