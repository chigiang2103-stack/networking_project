"use client"

import { useCallback, useEffect, useState } from "react"
import Link from "next/link"
import { useParams, usePathname, useRouter } from "next/navigation"
import { AppWindow, Bell, ChartColumn, Inbox, LayoutGrid, LogOut, Palette, RadioTower, ScrollText, ShieldCheck, UserRound, X } from "lucide-react"
import { toast } from "sonner"
import { ChildContext } from "@/components/child-context"
import { Hero, Rail, WeekWave } from "@/components/glass/overview"
import { useParent } from "@/components/glass/parent-context"
import { GlassLogo, GlassStage } from "@/components/glass/stage"
import { ThemeCustomizer } from "@/components/glass/theme"
import { Gate } from "@/components/states"
import { useLoad } from "@/hooks/use-load"
import { api, errText, send } from "@/lib/api"
import type { Child, Device, KidRequest, Policy, Report } from "@/lib/types"
import { formatVn } from "@/lib/time"

const NAV = [
  ["", "Tổng quan", "Bé hôm nay", LayoutGrid],
  ["/apps", "Ứng dụng & Khung giờ", "Hạn mức mỗi ngày, ngân sách và khung giờ từng nhóm, ứng dụng bị chặn, lịch tuần", AppWindow],
  ["/web", "Lọc web DNS", "Lọc ở tầng DNS theo tên miền, không giải mã HTTPS", ShieldCheck],
  ["/reports", "Báo cáo ngày & tuần", "Chỉ là con số thời lượng; dữ liệu tự xóa sau 90 ngày", ChartColumn],
  ["/requests", "Yêu cầu từ con", "Bé xin thêm giờ hoặc báo chặn nhầm, kèm lý do", Inbox],
  ["/remote", "Điều khiển từ xa", "Mọi lệnh đều hiện thông báo công khai trên máy bé", RadioTower],
  ["/profile", "Hồ sơ & Độ tuổi", "Mẫu luật theo tuổi, sự đồng ý của bé, xóa dữ liệu", UserRound],
  ["/audit", "Nhật ký thay đổi", "Ai đổi gì, lúc nào; bé cũng xem được", ScrollText],
] as const

const ONLINE_MS = 3 * 60_000

export default function ChildLayout({ children }: { children: React.ReactNode }) {
  const { id } = useParams<{ id: string }>()
  const pathname = usePathname()
  const router = useRouter()
  const parent = useParent()
  const base = `/children/${id}`
  const child = useLoad(() => api<Child>(`/api/children/${id}`), [id, pathname])
  const policy = useLoad(() => api<Policy>(`/api/children/${id}/policy`), [id, pathname])
  const today = useLoad(() => api<Report>(`/api/children/${id}/reports?range=day`), [id, pathname])
  const week = useLoad(() => api<Report>(`/api/children/${id}/reports?range=week`), [id, pathname])
  const devices = useLoad(() => api<Device[]>(`/api/children/${id}/devices`), [id, pathname])
  const pending = useLoad(() => api<KidRequest[]>(`/api/children/${id}/requests?status=pending`), [id, pathname])
  const [themeOpen, setThemeOpen] = useState(false)
  const [now, setNow] = useState(() => Date.now())
  const r1 = child.reload, r2 = policy.reload, r3 = today.reload, r4 = week.reload, r5 = devices.reload, r6 = pending.reload
  const reloadAll = useCallback(() => {
    setNow(Date.now())
    for (const r of [r1, r2, r3, r4, r5, r6]) r()
  }, [r1, r2, r3, r4, r5, r6])

  // drawers change data (policy, requests, devices): the route is part of every load key, so moving
  // between drawers refreshes the stage behind them; plus a refresh every 30 s
  useEffect(() => {
    const t = setInterval(reloadAll, 30_000)
    return () => clearInterval(t)
  }, [reloadAll])

  const active = NAV.find(([s]) => s && pathname === base + s) ?? null
  useEffect(() => {
    if (!active) return
    const esc = (e: KeyboardEvent) => e.key === "Escape" && router.push(base)
    window.addEventListener("keydown", esc)
    return () => window.removeEventListener("keydown", esc)
  }, [active, base, router])

  async function toChild() {
    try {
      const r = await send<{ url: string }>(`/api/children/${id}/kid-link`, "POST")
      router.push(new URL(r.url).pathname + new URL(r.url).search)
    } catch (e) {
      toast.error(errText(e))
    }
  }

  const live = (devices.data ?? []).filter((d) => !d.revoked)
  const lastSeen = live.map((d) => d.last_seen).filter(Boolean).sort().at(-1) ?? null
  const online = lastSeen != null && now - Date.parse(lastSeen.endsWith("Z") ? lastSeen : lastSeen + "Z") < ONLINE_MS
  const navIndex = Math.max(0, NAV.findIndex(([s]) => pathname === base + s))
  const nPending = pending.data?.length ?? 0

  return (
    <GlassStage drawer={!!active}>
      <aside className="g-sidebar" aria-label="Các mục">
        <GlassLogo />
        <nav>
          <span className="g-pip" aria-hidden style={{ top: `calc(${navIndex * 56 + 9.5} * var(--u))` }} />
          {NAV.map(([suffix, label, , Icon], i) => (
            <Link key={suffix} href={base + suffix} className="g-nav" aria-label={label} aria-current={pathname === base + suffix ? "page" : undefined} style={{ animationDelay: `${0.36 + i * 0.043}s` }}>
              <Icon aria-hidden />
              {suffix === "/requests" && nPending > 0 && <span className="g-dot" aria-hidden />}
              <span className="g-tip g-glass">{label}</span>
            </Link>
          ))}
        </nav>
        <button type="button" onClick={parent?.logout} className="g-nav g-bottom" aria-label="Đăng xuất">
          <LogOut aria-hidden />
          <span className="g-tip g-glass">Đăng xuất</span>
        </button>
      </aside>

      <header className="g-header">
        <div>
          <p className="g-hello">
            <span className={online ? "g-pulse" : "g-pulse off"} aria-hidden />
            {online ? "Đang chạy công khai · Agent Online" : lastSeen ? `Agent đồng bộ lần cuối ${formatVn(lastSeen)}` : "Chưa có máy nào được ghép đôi"}
          </p>
          <p className="g-title">{child.data ? `Gia đình Bé ${child.data.nickname}` : " "}</p>
        </div>
        <div className="g-tools">
          <div className="g-seg g-glass" role="group" aria-label="Chế độ xem">
            <button type="button" aria-pressed="true">
              App Phụ huynh
            </button>
            <button type="button" aria-pressed="false" onClick={toChild}>
              Máy của Trẻ (Agent)
            </button>
          </div>
          <button type="button" className="g-tool g-glass" aria-label="Màu và kính" aria-expanded={themeOpen} onClick={() => setThemeOpen(!themeOpen)}>
            <Palette aria-hidden />
          </button>
          <Link href={`${base}/requests`} className="g-tool g-glass" aria-label={`Yêu cầu đang chờ: ${nPending}`}>
            <Bell aria-hidden />
            {nPending > 0 && <span className="g-badge">{nPending}</span>}
          </Link>
          <span className="g-avatar" title={parent?.email} aria-label={`Phụ huynh ${parent?.email ?? ""}`}>
            {(parent?.email ?? "P").charAt(0).toUpperCase()}
          </span>
        </div>
      </header>
      {themeOpen && <ThemeCustomizer onClose={() => setThemeOpen(false)} />}

      <Gate state={child}>
        {(c) => (
          <ChildContext.Provider value={c}>
            {policy.data && today.data && <Hero child={c} policy={policy.data} today={today.data} />}
            {week.data && <WeekWave week={week.data} />}
            {policy.data && today.data && (
              <Rail base={base} child={c} policy={policy.data} today={today.data} devices={devices.data ?? []} pending={pending.data ?? []} reload={reloadAll} />
            )}
            {active && (
              <section className="g-drawer" role="dialog" aria-modal="false" aria-labelledby="g-drawer-h" data-lenis-prevent>
                <div className="g-drawer-head">
                  <div>
                    <h2 id="g-drawer-h">{active[1]}</h2>
                    <p>{active[2]}</p>
                  </div>
                  <Link href={base} className="g-tool g-glass" style={{ width: 44, height: 44 }} aria-label="Đóng, về Tổng quan">
                    <X aria-hidden />
                  </Link>
                </div>
                <div className="g-drawer-body">{children}</div>
              </section>
            )}
          </ChildContext.Provider>
        )}
      </Gate>
    </GlassStage>
  )
}
